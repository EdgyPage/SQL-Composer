"""The usability loop's scenarios and their answer keys (Toolbox 8.2, ticket 03).

Each scenario is a job a user does in Toolbox 9 (toolbox-9-build ticket 48): its words, its
key and the Project it starts from are 9's, and one asks for a table stored as Parquet and one
for a changed column. Each scenario's reference end, reached with the Toolbox in a prepared
run, passes its answer key. A Workflow scenario's key holds the rows its original Hive wrote,
or an independent query's, so its end passing checks the Workflow. An Excel scenario's key is
computed in Python from its workbook's raw rows, so its end passing checks the SQL its
formulas map to: COUNTIFS and AVERAGEIFS as a GROUP BY, a VLOOKUP as a join, a Power Query
filter as a WHERE, a fixed value and a value typed over a formula, each with no type left to
answer. And the committed scenarios are what their builder builds.
"""

from __future__ import annotations

import dataclasses
import re
import sys
from pathlib import Path

import openpyxl
import pytest
import usability_builder_files
import usability_loop
import usability_scenario_files
from conftest import forget_the_projects_modules
from words_of_8_x import OF_8_X, check_teaches_nothing_of_8_x
from workflow_warehouse import SavedWarehouse

SCENARIOS = sorted(usability_scenario_files.scenarios())
LOOP_DOC = usability_loop.ROOT / "docs" / "usability-loop.md"
# The scenario that upgrades a Project an older Toolbox left.
UPGRADES = "H2"
# What the score says of each wrong turn in SQL Builder.
WRONG_BECAUSE = {
    "B1": "the repo: .gitignore doesn't name inputs/", "B2": "region_sales.hql (other rows)",
    "B3": "store_report.hql (other rows)", "B4": "missing files: sql-builder-work/outputs/run_",
    "B5": "other rows in: mart_dev.latest_orders"}
# A file of a table in 9: under its Database's folder, by the table's own name.
A_TABLES_FILE = re.compile(r"tables/(?!\w*__)\w+/.+")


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
        files = list((run / "my_project" / "tables").glob("*/*.py"))
        assert files
        for path in files:
            assert "guessed" not in path.read_text(encoding="utf-8"), path


@pytest.mark.parametrize("scenario_id", sorted(usability_builder_files.WRONG_ENDS))
def test_a_likely_wrong_turn_in_sql_builder_fails_its_key(scenario_id: str, main_tree: Path,
                                                          tmp_path: Path) -> None:
    run = prepared_run(scenario_id, main_tree, tmp_path)
    try:
        usability_builder_files.WRONG_ENDS[scenario_id](run)
    finally:
        forget_the_projects_modules()
    result = usability_loop.score(usability_loop.read_scenario(scenario_id), run)
    assert not result.passed
    said = usability_loop.report_text(result, run)
    assert WRONG_BECAUSE[scenario_id] in said, said


@pytest.mark.parametrize("scenario_id", ["W1", "E1"])
def test_a_run_that_reached_no_end_fails_its_key(scenario_id: str, main_tree: Path,
                                                 tmp_path: Path) -> None:
    run = prepared_run(scenario_id, main_tree, tmp_path)
    result = usability_loop.score(usability_loop.read_scenario(scenario_id), run)
    assert not result.passed and result.missing_tables


def test_w14_fails_its_key_until_the_conversion_is_taken_out(main_tree: Path,
                                                             tmp_path: Path) -> None:
    # Its start, W13's end: the converted tables in dev and their files all there.
    run = prepared_run("W14", main_tree, tmp_path)
    result = usability_loop.score(usability_loop.read_scenario("W14"), run)
    assert not result.passed
    assert result.left_behind[:2] == ["mart_dev.owner_history", "mart_dev.priority_history"]
    assert "tables/mart_dev/owner_history.py" in result.left_behind
    assert "tables/mart_dev/priority_history.py" in result.left_behind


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
        "B5", "E4", "H1", "H2"]
    of_sql_builder = {"B1": ["owner"], "B2": ["colleague"], "B3": ["colleague"],
                      "B4": ["colleague"], "B5": ["colleague", "converter"]}
    for each in chosen:
        roles = [phase.role for phase in each.phases]
        expected = ["non_technical", "converter"] if each.id.startswith("E") else ["technical"]
        assert roles == of_sql_builder.get(each.id, expected), each.id


# --- A job of 9's ----------------------------------------------------------------------------


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_a_scenarios_job_says_nothing_of_8_x(scenario_id: str) -> None:
    chosen = usability_loop.read_scenario(scenario_id)
    check_teaches_nothing_of_8_x("\n".join([chosen.title, *(phase.job
                                                             for phase in chosen.phases)]))


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_a_scenarios_key_asks_for_9s_files(scenario_id: str) -> None:
    key = usability_loop.read_answer_key(usability_loop.read_scenario(scenario_id))
    files = [each if isinstance(each, dict) else {"path": each}
             for each in key.get("files", [])]
    paths = [each["path"] for each in files]
    texts = [text for each in files for kind in ("holds", "lacks")
             for text in each.get(kind, [])]
    if scenario_id != UPGRADES:  # an upgraded Project has none of 8.x's files left
        paths += key.get("gone", {}).get("paths", [])
    assert [text for text in [*paths, *texts] if OF_8_X.search(text)] == []
    assert [path for path in paths
            if path.startswith("tables/") and not A_TABLES_FILE.fullmatch(path)] == []


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_a_scenario_starts_from_a_project_of_9_unless_it_upgrades_one(scenario_id: str) -> None:
    project = usability_loop.read_scenario(scenario_id).project
    if scenario_id == UPGRADES:
        assert project.startswith("tests/upgrade_from/8.1")
    else:
        assert not project or project.startswith("example_projects/")


def test_a_dev_scenario_asks_for_a_table_stored_as_parquet() -> None:
    asking = []
    for scenario_id in SCENARIOS:
        chosen = usability_loop.read_scenario(scenario_id)
        key = usability_loop.read_answer_key(chosen)
        in_a_tables_file = [text for each in key.get("files", []) if isinstance(each, dict)
                            and A_TABLES_FILE.fullmatch(each["path"])
                            for text in each.get("holds", [])]
        said = " ".join(phase.job for phase in chosen.phases)
        if (chosen.split == "dev" and "parquet" in said.lower()
                and any("PARQUET" in text for text in in_a_tables_file)):
            asking.append(scenario_id)
    assert asking


def test_a_dev_scenario_changes_a_column_of_a_table_its_warehouse_holds(
        main_tree: Path, tmp_path: Path) -> None:
    changing = []
    for scenario_id in SCENARIOS:
        chosen = usability_loop.read_scenario(scenario_id)
        if chosen.split != "dev" or not usability_loop.has_a_project(chosen):
            continue
        try:
            run = prepared_run(scenario_id, main_tree, tmp_path / scenario_id)
        finally:
            forget_the_projects_modules()
        held = SavedWarehouse(run / "_loop" / "warehouse.json").tables
        wanted = usability_loop.read_answer_key(chosen).get("tables", {})
        if any(name in held and set(held[name].columns) != set(table["columns"])
               for name, table in wanted.items()):
            changing.append(scenario_id)
    assert changing


def test_the_loops_doc_says_what_is_true_of_the_scenarios() -> None:
    doc = LOOP_DOC.read_text(encoding="utf-8")
    chosen = {each: usability_loop.read_scenario(each) for each in SCENARIOS}
    assert set(re.findall(r"\b[BWEH]\d+\b", doc)) <= set(chosen)
    listed = re.search(r"starts from a\s+Project \(([^)]*)\)", doc)
    assert listed is not None
    assert sorted(re.findall(r"\w+", listed[1])) == sorted(
        name for name, each in chosen.items() if usability_loop.has_a_project(each))
    folders = set(re.findall(r"\b(?:tests/upgrade_from|example_projects)/[\w./]*\w", doc))
    assert folders <= {each.project for each in chosen.values()}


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
