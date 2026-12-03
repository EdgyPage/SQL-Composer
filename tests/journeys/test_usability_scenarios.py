"""The usability loop's scenarios and their answer keys (Toolbox 8.2, ticket 03).

Each scenario's reference end, reached with the Toolbox in a prepared run, passes its answer
key. A Workflow scenario's key holds the rows its original Hive wrote, or an independent
query's, so its end passing checks the Workflow: a conversion of CTEs, CREATE statements, a
staging table and a FROM with several INSERTs, its compare and promotion; Script tags answered
with text, a Run value, or a Hivevar its scheduler gives, exported with its .hivevars file
(W9, Toolbox 8.7); a new table from its Template or from a query; Table references; a change to
a Saved table; a Scheduled run made through the schedule Workflow (W8, since 8.7); a change
found in the Lineage difference (W10, Toolbox 8.8); a History table whose day Hive works out,
its kind accepted and its Seed copied from its original (W11, Toolbox 8.10); a long script's
Final query kept as a History table with a New-rows write, its Original named, partitioned as
its Original, and written twice with no row added again (W12, Toolbox 8.10); two scripts that
keep a table's newest version of each job through a staging table and a snapshot view, one
loading staging by INSERT INTO and one by INSERT OVERWRITE, converted into Newest-version
writes with neither staging table nor snapshot view kept (W13, Toolbox 8.11); a Conversion
given up and taken out whole, its tables out of the Dev Database and nothing of it left in the
Project (W14, Toolbox 8.11); an upgrade. An Excel
scenario's key is computed in Python from its workbook's raw rows, so its end passing checks the
SQL its formulas map to: COUNTIFS and AVERAGEIFS as a GROUP BY, a VLOOKUP as a join, a Power
Query filter as a WHERE, a fixed value and a value typed over a formula, each with no type left
to answer. And the committed scenarios are what their builder builds.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import openpyxl
import pytest
import usability_loop
import usability_scenario_files
from conftest import forget_the_projects_modules

SCENARIOS = sorted(usability_scenario_files.scenarios())


@pytest.fixture
def main_tree(tmp_path: Path) -> Path:
    """A main tree for a run whose end the Toolbox reaches: the reference ends read none."""
    main = tmp_path / "main_tree"
    (main / "copilot").mkdir(parents=True)
    return main


def prepared_run(scenario_id: str, main_tree: Path, tmp_path: Path) -> Path:
    # Its list of what it reads of main left empty, as this main tree holds none of it.
    chosen = dataclasses.replace(usability_loop.read_scenario(scenario_id),
                                 reads={})
    # fresh: a held-out scenario that passed at this Toolbox version is memoized, and
    # prepare refuses it, but this test checks its key, not the memo.
    return usability_loop.prepare(chosen, tmp_path / "run", main=main_tree,
                                  python=Path(sys.executable), fresh=True)


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_each_scenarios_reference_end_passes_its_answer_key(
        scenario_id: str, main_tree: Path, tmp_path: Path) -> None:
    run = prepared_run(scenario_id, main_tree, tmp_path)
    try:
        usability_scenario_files.reference_end(scenario_id, run)
    finally:
        forget_the_projects_modules()
    result = usability_loop.score(usability_loop.read_scenario(scenario_id), run)
    assert result.passed, usability_loop.report_text(result, run)
    if scenario_id.startswith("E"):  # each column's type told by what it reads (ticket 08)
        for path in run.rglob("references/*.py"):
            assert "guessed" not in path.read_text(encoding="utf-8"), path


@pytest.mark.parametrize("scenario_id", ["W1", "E1"])
def test_a_run_that_reached_no_end_fails_its_key(scenario_id: str, main_tree: Path,
                                                 tmp_path: Path) -> None:
    run = prepared_run(scenario_id, main_tree, tmp_path)
    result = usability_loop.score(usability_loop.read_scenario(scenario_id), run)
    assert not result.passed and result.missing_tables


def test_w14_fails_its_key_until_the_conversion_is_taken_out(main_tree: Path,
                                                             tmp_path: Path) -> None:
    # Its start, W13's end: the Conversion, its tables in dev and its files all there.
    run = prepared_run("W14", main_tree, tmp_path)
    result = usability_loop.score(usability_loop.read_scenario("W14"), run)
    assert not result.passed
    assert result.left_behind[:2] == ["mart_dev.owner_history", "mart_dev.priority_history"]
    assert "tables/mart_dev__owner_history" in result.left_behind
    assert "admin/workflows/convert/finished/state" in result.left_behind
    assert result.missing_files == [
        "admin/workflows/convert/convert.ipynb (without NAME = '')"]


def test_w13_fails_its_key_before_the_scripts_are_converted(main_tree: Path,
                                                            tmp_path: Path) -> None:
    run = prepared_run("W13", main_tree, tmp_path)
    result = usability_loop.score(usability_loop.read_scenario("W13"), run)
    assert not result.passed
    assert result.missing_tables == ["mart_dev.owner_history", "mart_dev.priority_history"]


def test_the_scenarios_are_split_and_phased_as_the_map_says() -> None:
    chosen = [usability_loop.read_scenario(each) for each in SCENARIOS]
    splits = {each.id: each.split for each in chosen}
    assert sorted(name for name, split in splits.items() if split == "held_out") == [
        "E4", "H1", "H2"]
    for each in chosen:
        roles = [phase.role for phase in each.phases]
        expected = ["non_technical", "converter"] if each.id.startswith("E") else ["technical"]
        assert roles == expected, each.id


def _workbook_values(path: Path) -> dict[str, list[tuple[object, ...]]]:
    workbook = openpyxl.load_workbook(path)
    return {sheet.title: list(sheet.iter_rows(values_only=True))
            for sheet in workbook.worksheets}


def test_the_committed_scenarios_are_what_their_builder_builds(tmp_path: Path) -> None:
    try:
        usability_scenario_files.build(tmp_path)
    finally:
        forget_the_projects_modules()
    committed = usability_scenario_files.FOLDER
    built_files = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*")
                         if path.is_file())
    assert built_files == sorted(path.relative_to(committed) for path in committed.rglob("*")
                                 if path.is_file())
    for relative in built_files:
        if relative.suffix == ".xlsx":
            assert _workbook_values(tmp_path / relative) == _workbook_values(
                committed / relative), relative
        else:
            assert (tmp_path / relative).read_text(encoding="utf-8") == (
                committed / relative).read_text(encoding="utf-8"), relative
