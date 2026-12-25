"""The Unchecked statement: unchecked_hive(...) runs Hive written by hand, as a Statement is
run.

Map family 3 and ADR 0006. No Guard, Warning or Load limit looks inside it. show_hive and the
dry run mark it, and text starting DROP, ALTER or TRUNCATE gets a note at your own line, naming
the admin function that does the job checked, where one does. Each run of one is logged in the
Admin log (tests/test_admin_log.py), and Lineage draws it as one opaque step
(tests/test_lineage.py).
"""

from __future__ import annotations

import warnings
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest
from conftest import toolbox_module

import example_database
from sqlglot_composer import (
    FROM,
    SELECT,
    WHERE,
    UncheckedStatement,
    equals,
    hive_settings,
    run_execute,
    run_query,
    set_admin_log,
    set_load_limits,
    show_hive,
    statement,
    to_hive,
    unchecked_hive,
)

job_runs = example_database.job_runs


@pytest.fixture(autouse=True)
def admin_log_in_tmp(tmp_path: Path) -> None:
    """Every run here logs into a file of its own, never beside the tests."""
    set_admin_log(tmp_path / "admin_log.md")


def no_note(text: str) -> UncheckedStatement:
    """unchecked_hive(text), checked to give no note."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return unchecked_hive(text)


# --- The text, as written --------------------------------------------------------------------


def test_its_hive_is_the_text_as_written_without_a_last_semicolon() -> None:
    text = "SELECT run_id\nFROM ops.job_runs\nWHERE dt = '2026-09-24'"
    assert to_hive(no_note(f"  {text} ;\n")) == text


def test_a_hive_variable_and_braces_are_kept_as_written() -> None:
    text = ("SELECT run_id FROM ops.job_runs "
            "WHERE dt <= ${hivevar:run_day} AND status RLIKE 'F{2}'")
    assert to_hive(no_note(text)) == text


def test_no_load_limit_looks_inside_it() -> None:
    set_load_limits(rows=10)
    text = "SELECT * FROM ops.job_runs"
    assert to_hive(no_note(text)) == text


@pytest.mark.parametrize("given, said", [(None, "None"), (42, "42"), ("  ;\n", "no Hive")],
                         ids=["None", "a number", "blank"])
def test_what_isnt_hive_text_is_refused(given: str | int | None, said: str) -> None:
    with pytest.raises((TypeError, ValueError)) as refused:
        unchecked_hive(given)
    assert said in str(refused.value)


def test_it_says_how_to_see_it() -> None:
    assert repr(no_note("SELECT 1")) == (
        "<Unchecked statement - show_hive(...) shows its Hive>")


# --- Shown and run as a Statement is ---------------------------------------------------------


def test_show_hive_marks_it_as_unchecked(capsys: pytest.CaptureFixture[str]) -> None:
    show_hive(no_note("SELECT 1"))
    assert capsys.readouterr().out == (
        "-- Unchecked statement, written by hand: no Guard, Warning or Load limit looked "
        "inside\nSELECT 1;\n")


def test_show_hive_puts_the_semicolon_after_a_last_comment_on_its_own_line(
        capsys: pytest.CaptureFixture[str]) -> None:
    show_hive(no_note("SELECT 1 -- the one row\n"))
    assert capsys.readouterr().out.endswith("\nSELECT 1 -- the one row\n;\n")


@pytest.mark.parametrize(("text", "end"), [
    ("/* the day's */ SELECT 1 -- it's one", "\n;"),
    ("SELECT 1 /* the day's\nrow */, 2 -- it's two", "\n;"),
    ("SELECT '/*', 1 -- it's one", "\n;"),
    ("SELECT 'two\\\n -- lines'", ";"),
    ("SELECT 1 /* the day's */", ";"),
])
def test_an_apostrophe_in_a_comment_hides_no_comment_after_it(
        text: str, end: str, capsys: pytest.CaptureFixture[str]) -> None:
    show_hive(no_note(text))
    assert capsys.readouterr().out.endswith(f"\n{text}{end}\n")
    show_hive(no_note("SELECT '--' AS dashes"))
    assert capsys.readouterr().out.endswith("\nSELECT '--' AS dashes;\n")


def test_a_dry_run_marks_it_among_the_statements(capsys: pytest.CaptureFixture[str]) -> None:
    settings = hive_settings("map_joins")
    by_hand = no_note("SELECT 1")
    read_day = statement(SELECT(job_runs.run_id), FROM(job_runs),
                         WHERE(equals(job_runs.dt, "2026-09-24")))
    show_hive(settings, by_hand, read_day)
    out = capsys.readouterr().out
    assert ("\n\n-- 2 of 3: by_hand\n-- Unchecked statement, written by hand: no Guard, "
            "Warning or Load limit looked inside\nSELECT 1;\n\n-- 3 of 3: read_day\n"
            in out)


def recording() -> tuple[Callable[[str], pd.DataFrame], Callable[[str], None],
                         list[tuple[str, str]]]:
    """A query and an execute that keep each Hive they are given, with which of them it went
    to: the query gives back one row, the execute nothing."""
    sent = []

    def query(hive: str) -> pd.DataFrame:
        sent.append(("query", hive))
        return pd.DataFrame({"runs": [4]})

    def execute(hive: str) -> None:
        sent.append(("execute", hive))

    return query, execute, sent


def test_run_query_sends_the_text_to_query_and_gives_back_its_rows() -> None:
    query, _, sent = recording()
    rows = run_query(no_note("SELECT 1;"), query)
    assert rows["runs"].tolist() == [4]
    assert sent == [("query", "SELECT 1")]


def test_run_execute_sends_the_text_to_execute_and_gives_back_none() -> None:
    _, execute, sent = recording()
    by_hand = no_note("INSERT OVERWRITE TABLE mart.d SELECT 1")
    assert run_execute(by_hand, execute) is None
    assert sent == [("execute", "INSERT OVERWRITE TABLE mart.d SELECT 1")]


def test_you_pick_the_call_whatever_the_text_says() -> None:
    """The Toolbox doesn't read the text to choose: a SELECT sent with run_execute goes to
    execute, as you asked."""
    _, execute, sent = recording()
    run_execute(no_note("SELECT 1"), execute)
    assert sent == [("execute", "SELECT 1")]


def test_it_runs_on_the_example_database() -> None:
    rows = run_query(no_note("SELECT COUNT(*) AS runs FROM ops.job_runs "
                             "WHERE dt = '2026-09-24'"),
                     example_database.query)
    assert rows["runs"].tolist() == [4]  # run_id 101 to 104


# --- The note on DROP, ALTER and TRUNCATE ----------------------------------------------------


@pytest.mark.parametrize("text, function", [
    ("TRUNCATE TABLE mart.daily_runs", "admin.drop_partitions"),
    ("truncate table mart.daily_runs partition (dt='2026-09-24')", "admin.drop_partitions"),
    ("DROP TABLE IF EXISTS mart.daily_runs", "admin.drop_table"),
    ("ALTER TABLE mart.daily_runs DROP IF EXISTS PARTITION (dt < '2025-01-01')",
     "admin.drop_partitions"),
    ("ALTER TABLE mart.daily_runs ADD COLUMNS (late bigint)", "admin.add_columns"),
    ("ALTER TABLE mart.daily_runs SET TBLPROPERTIES ('external.table.purge'='true')",
     "admin.set_properties"),
    ("ALTER TABLE mart.daily_runs SET LOCATION '/data/mart/daily_runs'",
     "admin.set_location"),
    ("-- tidy up\n  Drop table mart.daily_runs", "admin.drop_table"),
    ("/* the team's */ DROP TABLE mart.daily_runs", "admin.drop_table"),
], ids=["truncate", "truncate a partition", "drop table", "drop partition", "add columns",
        "tblproperties", "location", "after a comment", "after a block comment"])
def test_text_that_changes_a_table_gets_a_note_naming_the_admin_function(text: str,
                                                                         function: str) -> None:
    with pytest.warns(UserWarning) as noted:
        unchecked_hive(text)
    assert len(noted) == 1
    note = str(noted[0].message)
    assert note.startswith("This Unchecked statement ")
    assert f"{function}(" in note
    assert noted[0].filename == __file__


def test_truncate_notes_that_hive_refuses_it_on_an_external_table() -> None:
    with pytest.warns(UserWarning, match="refuses TRUNCATE on an external table"):
        unchecked_hive("TRUNCATE TABLE mart.daily_runs")


@pytest.mark.parametrize("text", ["DROP VIEW mart.v", "ALTER TABLE mart.daily_runs REPLACE "
                                  "COLUMNS (job_id bigint)"], ids=["drop view",
                                                                   "replace columns"])
def test_a_change_no_admin_function_does_gets_a_note_naming_none(text: str) -> None:
    with pytest.warns(UserWarning) as noted:
        unchecked_hive(text)
    note = str(noted[0].message)
    assert "admin." not in note
    assert "Admin log" in note


@pytest.mark.parametrize("text", ["SELECT 1", "INSERT OVERWRITE TABLE mart.d SELECT 1",
                                  "SELECT 'DROP TABLE x'", "MSCK REPAIR TABLE mart.d"])
def test_other_text_gets_no_note(text: str) -> None:
    no_note(text)


# --- The tables its text names (Toolbox 9 build, ticket 77) -----------------------------------
# A Scheduled run's order, the Lineage pages and the Admin log go by them.


def named(text: str) -> list[tuple[str, str]]:
    """Each table a text names, and whether it reads or writes it, in the text's order."""
    return toolbox_module("unchecked").tables_read_and_written(text)


@pytest.mark.parametrize("text, tables", [
    ("SELECT a.x FROM ops.a a, mart_dev.b b WHERE a.x = b.x",
     [("ops.a", "reads"), ("mart_dev.b", "reads")]),
    ("SELECT a.x FROM (ops.a a JOIN mart_dev.b b ON a.x = b.x)",
     [("ops.a", "reads"), ("mart_dev.b", "reads")]),
    ("SELECT * FROM (SELECT * FROM ops.a, ops.b) t, ops.c",
     [("ops.a", "reads"), ("ops.b", "reads"), ("ops.c", "reads")]),
    ("SELECT x FROM ops.a UNION ALL SELECT x FROM ops.b, OPS.C",
     [("ops.a", "reads"), ("ops.b", "reads"), ("ops.c", "reads")]),
    ("WITH t AS (SELECT * FROM ops.a, ops.b), u AS (SELECT * FROM t) "
     "INSERT OVERWRITE TABLE mart.c SELECT * FROM ops.d, u, t",
     [("ops.a", "reads"), ("ops.b", "reads"), ("mart.c", "writes"), ("ops.d", "reads")]),
    ("INSERT INTO mart.c PARTITION (dt = '2026-09-24') SELECT * FROM mart.c, `ops`.`a` a",
     [("mart.c", "writes"), ("mart.c", "reads"), ("ops.a", "reads")]),
    ("CREATE TABLE IF NOT EXISTS mart.c STORED AS ORC AS SELECT * FROM ops.a, ops.b",
     [("mart.c", "writes"), ("ops.a", "reads"), ("ops.b", "reads")]),
    ("SELECT x FROM ops.a, ops.b; SELECT y FROM ops.c, ops.d;",
     [("ops.a", "reads"), ("ops.b", "reads"), ("ops.c", "reads"), ("ops.d", "reads")]),
], ids=["a comma", "a join in brackets", "a comma in a sub-query", "a comma in a UNION",
        "a comma in a WITH", "a comma in an INSERT", "a comma in a CREATE", "two statements"])
def test_every_table_a_from_lists_is_read(text: str, tables: list[tuple[str, str]]) -> None:
    assert named(text) == tables


@pytest.mark.parametrize("text", [
    "SELECT EXTRACT(YEAR FROM dt) FROM ops.job_runs",
    "SELECT TRIM(BOTH ' ' FROM status) FROM ops.job_runs",
    "SELECT run_id FROM ops.job_runs WHERE status IS NOT DISTINCT FROM shown",
    "SELECT -- taken from the old job\n job_id, EXTRACT(YEAR FROM dt) FROM ops.job_runs",
    "WITH runs AS (SELECT * FROM ops.job_runs) SELECT * FROM runs r, runs s",
], ids=["extract", "trim", "is not distinct from", "a comment", "a WITH's name"])
def test_what_isnt_a_table_after_from_is_left_out(text: str) -> None:
    assert named(text) == [("ops.job_runs", "reads")]


@pytest.mark.parametrize("text, tables", [
    ("MERGE INTO mart.c c USING ops.a a ON c.x = a.x WHEN MATCHED THEN UPDATE SET y = a.y "
     "WHEN NOT MATCHED THEN INSERT VALUES (a.x, a.y)",
     [("mart.c", "writes"), ("ops.a", "reads")]),
    ("CREATE OR REPLACE VIEW mart.v AS SELECT * FROM ops.a",
     [("mart.v", "writes"), ("ops.a", "reads")]),
    ("CREATE TEMPORARY TABLE today_runs AS SELECT * FROM ops.a",
     [("today_runs", "writes"), ("ops.a", "reads")]),
    ("WITH c AS (SELECT * FROM ops.a) INSERT OVERWRITE TABLE c SELECT * FROM c",
     [("ops.a", "reads"), ("c", "writes")]),
    ("INSERT OVERWRITE DIRECTORY '/data/out' SELECT * FROM ops.a",
     [("ops.a", "reads")]),
], ids=["merge", "a view", "a temporary table", "a table named as its WITH", "a folder"])
def test_what_a_query_writes_is_the_table_it_fills(text: str, tables: list[tuple[str, str]]
                                                   ) -> None:
    assert named(text) == tables


TWO_INSERTS = "INSERT OVERWRITE TABLE mart.b SELECT a.x INSERT INTO TABLE mart.c SELECT a.y"


def test_each_insert_after_one_from_writes_its_table() -> None:
    assert named(f"FROM ops.a a {TWO_INSERTS}") == [
        ("ops.a", "reads"), ("mart.b", "writes"), ("mart.c", "writes")]


@pytest.mark.skipif(toolbox_module("writing").tables_in_query(f"FROM a {TWO_INSERTS}") is None,
                    reason="sqlglot 30.19.0 can't read one FROM with several INSERTs")
def test_every_table_one_from_lists_for_several_inserts_is_read() -> None:
    assert named(f"WITH t AS (SELECT * FROM ops.a) FROM t a, ops.d d {TWO_INSERTS}") == [
        ("ops.a", "reads"), ("ops.d", "reads"), ("mart.b", "writes"), ("mart.c", "writes")]


@pytest.mark.parametrize("text, tables", [
    ("ALTER TABLE mart.c DROP PARTITION (dt = '2026-09-24')", [("mart.c", "writes")]),
    ("DROP TABLE IF EXISTS mart.c", [("mart.c", "writes")]),
    ("CREATE TABLE mart.c LIKE ops.a", [("mart.c", "writes")]),
    ("CREATE EXTERNAL TABLE mart.c (x int) LOCATION '/data/c'", [("mart.c", "writes")]),
    ("DESCRIBE FORMATTED ops.a", []),
    ("MSCK REPAIR TABLE mart.c", [("mart.c", "writes")]),
    ("EXPLAIN SELECT x FROM ops.a", [("ops.a", "reads")]),
    ("SET hive.exec.parallel=true", []),
    ('INSERT OVERWRITE TABLE mart.c SELECT * FROM ops.a WHERE dt = <PARM="DAY"/>',
     [("mart.c", "writes"), ("ops.a", "reads")]),
    ("SELECT " + "(" * 3000 + "x" + ")" * 3000 + " FROM ops.a", [("ops.a", "reads")]),
], ids=["alter", "drop", "create like", "create", "describe", "msck", "explain", "set",
        "a script tag", "nested too deep to read"])
def test_any_other_text_is_read_by_its_words_and_prints_nothing(
        text: str, tables: list[tuple[str, str]], caplog: pytest.LogCaptureFixture) -> None:
    assert named(text) == tables
    assert caplog.records == []  # sqlglot's warning of a statement it keeps as a Command


@pytest.mark.parametrize("text, tables", [
    ("SELECT * FROM ${db}.jobs, ops.a, ${hivevar:runs} r", [("ops.a", "reads")]),
    ("INSERT OVERWRITE TABLE ${hivevar:db}.c SELECT * FROM ops.a", [("ops.a", "reads")]),
    ("SELECT * FROM mart.runs_${env}, ops.a", [("mart.runs_", "reads"), ("ops.a", "reads")]),
    ("INSERT OVERWRITE TABLE mart.runs_${env} SELECT 1", [("mart.runs_", "writes")]),
    ("SELECT * FROM mart.runs_${env} r, ops_${env}.a a, ${env}_ops.b, ops.c",
     [("mart.runs_", "reads"), ("ops_", "reads"), ("ops.c", "reads")]),
    ("SELECT * FROM mart.${runs}, ops.a", [("mart.", "reads"), ("ops.a", "reads")]),
    ("INSERT OVERWRITE TABLE mart.${runs} SELECT 1", [("mart.", "writes")]),
], ids=["it starts one read", "it starts one written", "it ends one read",
        "it ends one written", "part of each", "after the dot, read",
        "after the dot, written"])
def test_a_name_holding_a_hive_variable_is_known_by_what_comes_before_it(
        text: str, tables: list[tuple[str, str]]) -> None:
    """The one that writes it and the one that reads it get the same name, so a run still sends
    the write first."""
    assert named(text) == tables


# Each is given before the write of mart_dev.b that it reads.
@pytest.mark.parametrize("reader", [
    "INSERT OVERWRITE TABLE mart_dev.c SELECT a.x FROM ops.a a, mart_dev.b b WHERE a.x = b.x",
    "INSERT OVERWRITE TABLE mart_dev.c SELECT a.x FROM ops.a a JOIN mart_dev.b b ON a.x = b.x",
    "MERGE INTO mart_dev.c c USING mart_dev.b b ON c.x = b.x WHEN MATCHED THEN DELETE",
], ids=["a comma", "a join", "a merge"])
@pytest.mark.parametrize("writer", [
    "INSERT OVERWRITE TABLE mart_dev.b SELECT x FROM ops.d",
    "MERGE INTO mart_dev.b b USING ops.d d ON b.x = d.x WHEN MATCHED THEN DELETE",
    "CREATE OR REPLACE VIEW mart_dev.b AS SELECT x FROM ops.d",
], ids=["an insert", "a merge", "a view"])
def test_a_write_comes_before_the_statement_that_reads_it(reader: str, writer: str) -> None:
    given = [(no_note(reader), "reader"), (no_note(writer), "writer")]
    ordered = toolbox_module("graph").in_order(given)
    assert [name for _, name in ordered] == ["writer", "reader"]


INSERT_AND_READ = ("INSERT OVERWRITE TABLE mart.b SELECT a.x FROM ops.a a, mart.b b "
                   "WHERE a.x = b.x")
MERGE_AND_READ = ("MERGE INTO mart.b t USING (SELECT a.x FROM ops.a a JOIN mart.b b "
                  "ON a.x = b.x) s ON t.x = s.x WHEN MATCHED THEN DELETE")


@pytest.mark.parametrize("second", [
    "INSERT INTO TABLE mart.b SELECT x FROM ops.d", INSERT_AND_READ, MERGE_AND_READ,
], ids=["then an insert", "then an insert that reads it", "then a merge that reads it"])
@pytest.mark.parametrize("first", [INSERT_AND_READ, MERGE_AND_READ],
                         ids=["an insert that reads it", "a merge that reads it"])
def test_two_writes_of_one_table_are_sent_in_the_order_given(first: str, second: str) -> None:
    """Whether or not they read that table too: the second may add rows the first would write
    over. A read after a comma, and a MERGE's write, are told only by sqlglot."""
    given = [(no_note(first), "first"), (no_note(second), "second")]
    ordered = toolbox_module("graph").in_order(given)
    assert [name for _, name in ordered] == ["first", "second"]


@pytest.mark.parametrize("last", [["DROP TABLE IF EXISTS mart.staging"],
                                  ["TRUNCATE TABLE mart.staging"],
                                  ["TRUNCATE TABLE mart.staging", "DROP TABLE mart.staging"]],
                         ids=["dropped", "emptied", "emptied, then dropped"])
@pytest.mark.parametrize("reads", ["ops.a a, mart.staging s WHERE a.x = s.x",
                                   "ops.a a JOIN mart.staging s ON a.x = s.x"],
                         ids=["a comma", "a join"])
@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
def test_a_staging_table_is_dropped_or_emptied_after_what_reads_it(reads: str,
                                                                   last: list[str]) -> None:
    """A run that clears its staging table last keeps that order: cleared first, the staging
    table would have no rows to read."""
    texts = ["DROP TABLE IF EXISTS mart.staging",
             "CREATE TABLE mart.staging AS SELECT x FROM ops.d",
             f"INSERT OVERWRITE TABLE mart.c SELECT s.x FROM {reads}", *last]
    ordered = toolbox_module("graph").in_order([(unchecked_hive(text), text) for text in texts])
    assert [text for _, text in ordered] == texts


@pytest.mark.parametrize("clear", ["DROP TABLE mart.staging", "TRUNCATE TABLE mart.staging"],
                         ids=["dropped", "emptied"])
@pytest.mark.parametrize("comma_or_join", [",", "JOIN"], ids=["a comma", "a join"])
@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
def test_a_staging_table_filled_twice_is_read_after_each_fill(comma_or_join: str, clear: str
                                                              ) -> None:
    texts = ["INSERT INTO TABLE mart.staging SELECT x FROM ops.d",
             f"INSERT OVERWRITE TABLE mart.c SELECT s.x FROM ops.a a {comma_or_join} "
             "mart.staging s",
             clear,
             "INSERT INTO TABLE mart.staging SELECT x FROM ops.e",
             f"INSERT OVERWRITE TABLE mart.f SELECT s.x FROM ops.a a {comma_or_join} "
             "mart.staging s",
             clear]
    given = [(unchecked_hive(text), str(place)) for place, text in enumerate(texts)]
    ordered = toolbox_module("graph").in_order(given)
    assert [place for _, place in ordered] == ["0", "1", "2", "3", "4", "5"]


@pytest.mark.filterwarnings("ignore::sqlglot_composer.unchecked.UncheckedNote")
def test_a_table_dropped_and_made_again_is_read_once_it_is_made() -> None:
    texts = {"save": "INSERT OVERWRITE TABLE mart.c SELECT x FROM mart.staging",
             "clear": "DROP TABLE IF EXISTS mart.staging",
             "stage": "CREATE TABLE mart.staging AS SELECT x FROM ops.d"}
    given = [(unchecked_hive(text), name) for name, text in texts.items()]
    ordered = toolbox_module("graph").in_order(given)
    assert [name for _, name in ordered] == ["clear", "stage", "save"]
