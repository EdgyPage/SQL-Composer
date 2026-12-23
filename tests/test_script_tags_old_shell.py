"""A Script tag converted and answered through 8.x's shell: ticket 28 of toolbox-9-build
deletes this file with the shell. tests/test_script_tags.py holds how a tag is read.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module

import example_database
from sqlglot_composer import project, to_hive
notebooks = toolbox_module("notebooks")

BARE = ("INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)\n"
        "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
        'WHERE r.dt <= <PARM="PERIOD_END"/> GROUP BY r.job_id, r.dt;')
QUOTED = ("INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)\n"
          "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
          """WHERE r.dt <= '<PARM="run_month_2"/>' GROUP BY r.job_id, r.dt;""")
# A bare tag, with another name, in a staging table's CREATE ... AS, and the same tag twice.
STAGING = ("CREATE TEMPORARY TABLE long_runs AS\n"
           "SELECT r.job_id, r.dt FROM ops.job_runs r\n"
           'WHERE r.duration_mins >= <PARM="MinMins"/>;')
TWICE = ("INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)\n"
         "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
         'WHERE r.dt >= <PARM="PERIOD_END"/> AND r.dt <= <PARM="PERIOD_END"/>\n'
         "GROUP BY r.job_id, r.dt;")


# --- A batch with tags, converted -----------------------------------------------------------


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in, left off Python's path afterwards with its
    modules, which a convert puts there."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def test_a_batch_with_tags_makes_each_table_reading_tags_from_its_reference(
        started: Path) -> None:
    (started / "close.hql").write_text(STAGING + "\n" + TWICE.replace(
        "FROM ops.job_runs r", "FROM long_runs r") + "\nDROP TABLE long_runs;\n",
        encoding="utf-8")
    report = repr(project.convert("closing", files=["close.hql"],
                                  query=example_database.query, database="ops"))
    assert "mart_dev.daily_close_mart" in report
    stem = "mart_dev__daily_close_mart"
    reference = (started / "references" / f"{stem}.py").read_text(encoding="utf-8")
    # The staging table is folded in, so its tag is the reader's too.
    assert '    "MinMins": "<PARM=\\"MinMins\\"/>",  # bare' in reference
    assert '    "PERIOD_END": "<PARM=\\"PERIOD_END\\"/>",  # bare' in reference
    cells = notebooks.read_cells(started / "tables" / stem / f"{stem}.ipynb")
    logic = next(text for kind, text in cells if kind == "code" and text.startswith("# logic"))
    assert f"from references.{stem} import daily_close_mart, TAGS" in logic
    scan = (started / "tables" / stem / "conversion" / "scan.md").read_text(encoding="utf-8")
    # Each tag at its script's line: the staging table's on line 3, the reader's on line 6.
    assert 'close.hql, line 3: <PARM="MinMins"/>, a Script tag, bare. Answer it under' in scan
    assert 'close.hql, line 6: <PARM="PERIOD_END"/>, a Script tag, bare.' in scan
    assert "the same query" in scan
    in_dev = (started / "tables" / stem / "conversion" / "in_dev.hql").read_text(
        encoding="utf-8")
    assert '<= <PARM="PERIOD_END"/>' in in_dev
    # The script is read where it is (Toolbox 8.5): each statement of the table's write is
    # kept as the script wrote it, its tag with it.
    statement = (started / "tables" / stem / "conversion" / "statement.hql")
    assert '<= <PARM="PERIOD_END"/>' in statement.read_text(encoding="utf-8")


def test_a_multi_insert_keeps_the_script_and_its_tags_line(started: Path) -> None:
    hive = """FROM ops.job_runs r
INSERT OVERWRITE TABLE reports.failed SELECT r.run_id WHERE r.status = 'FAILED'
INSERT OVERWRITE TABLE reports.passed SELECT r.run_id WHERE r.status = 'SUCCESS'
  AND r.dt = <PARM="RUN_DAY"/>;
"""
    (started / "jobs.hql").write_text(hive, encoding="utf-8")
    project.convert("jobs", files=["jobs.hql"], query=example_database.query)
    folder = started / "tables" / "mart_dev__passed_reports" / "conversion"
    assert (folder / "statement.hql").read_text(encoding="utf-8") == hive
    scan = (folder / "scan.md").read_text(encoding="utf-8")
    assert 'jobs.hql, line 4: <PARM="RUN_DAY"/>' in scan


def test_a_staging_tables_tag_is_a_tag_of_each_table_it_is_folded_into(started: Path) -> None:
    second = TWICE.replace("mart.daily_close", "mart.weekly_close")
    (started / "close.hql").write_text(
        STAGING + "\n" + TWICE.replace("FROM ops.job_runs r", "FROM long_runs r") + "\n"
        + second.replace("FROM ops.job_runs r", "FROM long_runs r") + "\n", encoding="utf-8")
    project.convert("closing", files=["close.hql"], query=example_database.query,
                    database="ops")
    for stem in ("mart_dev__daily_close_mart", "mart_dev__weekly_close_mart"):
        reference = (started / "references" / f"{stem}.py").read_text(encoding="utf-8")
        assert '    "MinMins": "<PARM=\\"MinMins\\"/>",  # bare' in reference


def test_new_tables_query_with_a_tag_reads_it_too(started: Path) -> None:
    project.add_references(["ops.job_runs"], query=example_database.query)
    query = 'SELECT r.run_id, r.job_id\nFROM ops.job_runs r\nWHERE r.dt = <PARM="Day_1"/>'
    said = repr(project.new_table("mart_dev.failed_jobs", queries={"failed_jobs": query}))
    # A query given as text is kept as hive.hql in the Conversion folder's scripts/.
    assert '        "Day_1": "<FILL IN>",  # bare at hive.hql, line 3' in said
    reference = (started / "references" / "mart_dev__failed_jobs.py").read_text(
        encoding="utf-8")
    assert '    "Day_1": "<PARM=\\"Day_1\\"/>",  # bare' in reference
    scan = (started / "tables" / "mart_dev__failed_jobs" / "conversion" / "scan.md").read_text(
        encoding="utf-8")
    assert 'line 3: <PARM="Day_1"/>, a Script tag, bare.' in scan


def test_a_tag_where_no_value_goes_stops_the_batch_naming_its_line(started: Path) -> None:
    (started / "close.hql").write_text(
        'INSERT OVERWRITE TABLE mart.daily_close SELECT * FROM <PARM="SRC"/>;',
        encoding="utf-8")
    with pytest.raises(ValueError,
                       match=r"close.hql, line 1 has <PARM=\"SRC\"/> where a table's name"):
        project.convert("closing", files=["close.hql"], query=example_database.query,
                        database="ops")


# --- The tag Decision (ticket 03) -------------------------------------------------------------


def test_a_hive_variable_no_set_line_sets_is_named_when_written(started: Path) -> None:
    (started / "close.hql").write_text(BARE + "\n", encoding="utf-8")
    project.convert("closing", files=["close.hql"], query=example_database.query,
                    database="ops")
    said = repr(project.write_decisions(
        {"mart_dev.daily_close_mart": {"tags": {"PERIOD_END": "'${hivevar:period_end}'"}}}))
    assert "Wrote 1 answer into references/mart_dev__daily_close_mart.py." in said
    assert ("tags: PERIOD_END is '${hivevar:period_end}': written, but no SET line of its "
            "scripts sets hivevar:period_end") in said


def test_step_3_leaves_a_bare_tags_answer_an_operator_joins_unwritten(started: Path) -> None:
    (started / "close.hql").write_text(BARE + "\n", encoding="utf-8")
    project.convert("closing", files=["close.hql"], query=example_database.query,
                    database="ops")
    said = repr(project.write_decisions(
        {"mart_dev.daily_close_mart": {"tags": {"PERIOD_END": "5-3"}}}))
    assert ("tags: PERIOD_END stands bare, so the answer must be one value of a kind a program "
            "puts there") in said


def test_a_tag_answered_is_what_the_logic_writes_where_the_tag_stood(started: Path) -> None:
    (started / "close.hql").write_text(QUOTED + "\n", encoding="utf-8")
    project.convert("closing", files=["close.hql"], query=example_database.query,
                    database="ops")
    project.write_decisions({"mart_dev.daily_close_mart": {
        "location": "/data/team/mart_dev.db/daily_close", "tags": {"run_month_2": "2026-09"}}})
    hive = to_hive(project.load("mart_dev.daily_close_mart").write())
    assert "r.dt <= '2026-09'" in hive


def test_a_hive_variable_a_set_line_sets_is_named_as_sent_first(started: Path) -> None:
    (started / "close.hql").write_text("SET hivevar:period_end=2026-09-23;\n" + BARE + "\n",
                                       encoding="utf-8")
    project.convert("closing", files=["close.hql"], query=example_database.query,
                    database="ops")
    said = repr(project.write_decisions(
        {"mart_dev.daily_close_mart": {"tags": {"PERIOD_END": "'${hivevar:period_end}'"}}}))
    assert ("tags: PERIOD_END is '${hivevar:period_end}', which Hive fills in from the SET "
            "hivevar:period_end line its Table notebook's HIVE_SETTINGS keeps") in said


# --- DECISIONS printed to paste (ticket 05) --------------------------------------------------


def test_convert_and_check_print_the_decisions_to_paste(started: Path) -> None:
    (started / "close.hql").write_text(QUOTED + "\n", encoding="utf-8")
    said = repr(project.convert("closing", files=["close.hql"], query=example_database.query,
                                database="ops"))
    for printed in (said, repr(project.check())):
        assert ("\nPaste this over the DECISIONS = ... line of "
                "admin/workflows/convert/convert.ipynb, closing's decisions cell") in printed
        assert ("then fill in each <FILL IN> and check each guessed type:\n\n"
                "DECISIONS = {\n"
                '    "mart_dev.daily_close_mart": {\n'
                '        "location": "<FILL IN>",') in printed
        assert ('            "run_month_2": "<FILL IN>",  # inside quotes at close.hql, '
                "line 3:") in printed
