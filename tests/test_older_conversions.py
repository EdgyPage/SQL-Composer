"""The Upgrade reads again the scripts an older convert turned into tables (toolbox-9-build
ticket 70), and names each table that doesn't do what its script does.

`converted_by_8_10/project.json` holds the files of one Project that Toolbox 8.10 made, from
main: `project.start()`, then a `project.convert` for each script in it, its admin notebooks and
the other cells of its Table notebooks left out. Each script is named for what 8.10 got wrong in
it, or `right_...`. Each fault is held true twice: by `ByPlaceHive`, which runs the script
beside the upgraded table, and by the call the line gives, whose table gives the script's rows.
"""

from __future__ import annotations

import ast
import contextlib
import copy
import importlib
import io
import itertools
import json
import re
import shutil
import sys
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import NoReturn

import pandas as pd
import pytest
from conftest import project_on_the_path, tree_state
from converted_scripts import (
    BothRuns, Case, code_of, differences, silent_differences,
)
from sqlglot_checks.by_place_hive import ByPlaceHive, Held
from workflow_warehouse import Warehouse

from sqlglot_composer import Project, notebooks, onboarding, project_log, saved_tables
from sqlglot_composer.onboarding import converting, older_conversions

FROZEN = Path(__file__).parent / "converted_by_8_10" / "project.json"
FILES: dict[str, str] = json.loads(FROZEN.read_text(encoding="utf-8"))
CONVERT = "admin/workflows/convert"
PROJECT_MODULES = ("references", "tables", "building_blocks", "warehouse")
SETTLED = "RIGHT_AS_IT_IS = True"
MADE_AGAIN = "was made again, which mended its code alone"

# Each script, the table 8.10 got wrong in it, and what its line must say.
FAULTS = {
    "doubles": ("doubles", "each run adds its rows again.*empties the table first.*line 1"),
    "day_again": ("day_again", "each run adds its rows again.*their Partition first.*line 2"),
    "emptied_after": ("emptied_after", "each run adds its rows again.*after it.*line 5"),
    "replaces": ("replaces", "each run replaces the rows.*adds to them"),
    "leaves": ("leaves", "keeps rows your script takes out.*every Partition"),
    "leaves_old": ("leaves_old", "keeps rows your script takes out.*dt < '2026-09-23'"),
    "swapped": ("swapped", r"by position.*\n    job_id \| mins +\| job_id"),
    "swapped_union": ("swapped_union",
                      r"by position.*\n    job_id \(branch 2 .* \| mins +\| job_id"),
    "own_rows": ("own_stage", r"reads team_x\.own_rows, the original, for good"),
    "one_day": ("one_day", "hivevar:d the value 2026-09-23 everywhere.*line 6.*2026-09-24"),
    "spaced_day": ("spaced_day", "sets d to 2026 - 09 - 24, where your script sets 2026-09-24"),
    "taken_out": ("taken_out", "saves the rows of the write at taken_out.hql line 3"),
    "read_early": ("read_early", r"rows mart_dev\.stage_team_x holds once your whole script"),
    # Two columns of one name, from two tables.
    "swapped_join": ("swapped_join", r"\n    amount +\| o\.amount +\| r\.amount"),
    # Another branch gives each column the value this one should.
    "swapped_branch": ("swapped_branch", r"\n    job_id \(branch 2 .* \| mins +\| job_id"),
    "swapped_inside": ("swapped_inside", r"\n    job_id \(branch 2 .* \| mins +\| job_id"),
    # A star, of a table and of a query.
    "swapped_star": ("swapped_star", r"\n    job_name \| job_id +\| job_name"),
    "swapped_inner": ("swapped_inner", r"\n    job_id \| mins +\| job_id"),
    # Saved with a byte order mark.
    "with_a_mark": ("with_a_mark", "each run adds its rows again.*empties the table first"),
    # Named by two batches: made by the first, and made again, over it, by the second.
    "wrong_twice_daily": ("wrong_twice", "adds its rows again.*wrong_twice_daily.hql line 2"),
    "same_twice_another": ("same_twice", "adds its rows again.*same_twice_another.hql line 1"),
}
RIGHT = ["right_day", "right_adds", "right_emptied", "right_set", "right_newest", "right_join",
         "right_star", "right_with_a_mark", "right_twice_daily"]
# The tables of a script that has several, in the order they are written.
IN_TURN = {
    "emptied_after": ("emptied_after", "read_it"),
    "own_rows": ("own_stage", "own_rows"),
    "read_early": ("stage", "read_early", "read_late"),
    "wrong_twice_daily": ("wrong_twice",),
    "same_twice_another": ("same_twice",),
    "right_twice_daily": ("right_twice",),
}


@pytest.fixture(scope="module")
def upgraded(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The 8.10 Project, upgraded once: each test takes a copy."""
    root = tmp_path_factory.mktemp("converted_by_8_10") / "project"
    _write_the_frozen_project(root)
    _upgrade(root)
    return root


@pytest.fixture
def project(upgraded: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    root = shutil.copytree(upgraded, tmp_path / "project")
    monkeypatch.chdir(root / "admin")
    with project_on_the_path(root, PROJECT_MODULES):
        yield root


def _write_the_frozen_project(root: Path, files: dict[str, str] = FILES) -> None:
    for relative, text in files.items():
        path = root / relative
        # A batch 8.10 has compared is in finished/, its script where it was.
        if relative.startswith(f"{CONVERT}/swapped/"):
            path = root / CONVERT / "finished" / relative.removeprefix(f"{CONVERT}/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _upgrade(root: Path) -> str:
    with (project_on_the_path(root, PROJECT_MODULES), contextlib.chdir(root),
          warnings.catch_warnings()):
        warnings.simplefilter("ignore")
        return repr(Project(root).upgrade())


def _overwrite(file: str) -> dict[str, str]:
    """The answers for a table an older convert made, its script carried beside it by the
    Upgrade (toolbox-9-build ticket 86)."""
    return {file: "overwrite", file.replace(".py", ".original.hql"): "overwrite"}


def _file_of(name: str) -> str:
    return f"tables/{name.replace('.', '/')}.py"


def _dev(short: str) -> str:
    return f"mart_dev.{short}_team_x"


def _lines(root: Path, query: Callable[[str], pd.DataFrame] | None = None) -> dict[str, str]:
    """Each line project.check() says of a converted table, by the table's file."""
    found = {}
    for line in Project(root).check(query).lines:
        if SETTLED in line:
            found[line.split(" ", 1)[0]] = line
    return found


def _script(name: str) -> str:
    return FILES[f"{CONVERT}/{name}.hql"].removeprefix("\ufeff")


def _case(name: str) -> Case:
    """A script over the tables it writes, each there already with rows in it."""
    script = _script(name)
    created = re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?(\S+ \([^;]*);", script)
    if name == "own_rows":
        created = ["team_x.own_rows (job_id BIGINT, mins BIGINT)"]
    return Case("".join(f"CREATE TABLE {each};\n" for each in created), {"given.hql": script},
                written_in_turn=tuple(map(_dev, IN_TURN.get(name, (name,)))))


def _query_of(name: str) -> ByPlaceHive:
    hive = ByPlaceHive()
    hive.execute(_case(name).before)
    return hive


def _convert_as_said(line: str, hive: ByPlaceHive, **more: dict[str, str]) -> None:
    """Make the call a line gives, onboarding.convert(...), with what it gives."""
    [written] = [each for each in line.splitlines() if "onboarding.convert(" in each]
    call = ast.parse(written.strip(), mode="eval").body
    assert ast.unparse(call.func) == "onboarding.convert"
    given = {each.arg: each.value for each in call.keywords}
    assert ast.unparse(given.pop("query")) == "query"
    onboarding.convert(ast.literal_eval(call.args[0]), query=hive.query, **more,
                       **{name: ast.literal_eval(value) for name, value in given.items()})


def _run_the_call(line: str, hive: ByPlaceHive) -> str:
    """Run the call a line gives, as it stands: it stops before it writes over a file, and runs
    with the answers it shows. What it printed."""
    with pytest.raises(FileExistsError) as stopped:
        _convert_as_said(line, hive)
    answers = ast.literal_eval(str(stopped.value).partition("OVERWRITE = ")[2])
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        _convert_as_said(line, hive, overwrite=answers)
    return printed.getvalue()


# --- What is named ----------------------------------------------------------------------------


@pytest.mark.parametrize(("table", "said"), FAULTS.values(), ids=FAULTS)
def test_check_names_each_table_an_older_convert_got_wrong(
        project: Path, table: str, said: str) -> None:
    line = _lines(project)[_file_of(_dev(table))]
    assert re.search(said, line, re.DOTALL), line
    assert line.count("onboarding.convert(") == 1


def test_only_the_wrong_tables_are_named(project: Path) -> None:
    named = {_file_of(_dev(table)) for table, _ in FAULTS.values()}
    others = {_file_of("mart_dev.renamed"), _file_of("mart.doubles_team_x"),
              _file_of(_dev("as_text")), _file_of(_dev("refused")),
              _file_of("mart_dev.after_use_default"), _file_of(_dev("use_reads")),
              _file_of(_dev("renamed_new"))}
    assert set(_lines(project)) == named | others


def test_the_checklist_holds_each_line_once(project: Path) -> None:
    checklist = (project / "admin/upgrade_9.0.md").read_text(encoding="utf-8")
    to_do = checklist.partition("## For you to do")[2]
    lines = _lines(project)
    assert [to_do.count(f"- [ ] {line}") for line in lines.values()] == [1] * len(lines)
    assert "Nothing:" not in to_do


def test_the_upgrade_says_how_many_tables_to_check(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _write_the_frozen_project(root)
    assert f"9.0: {len(FAULTS) + 8} converted tables to check" in _upgrade(root)


@pytest.mark.parametrize("name", FAULTS)
def test_the_named_table_does_give_other_rows_than_its_script(project: Path, name: str) -> None:
    assert differences(project, _case(name))


@pytest.mark.parametrize("name", RIGHT)
def test_a_table_that_isnt_named_gives_its_scripts_rows(project: Path, name: str) -> None:
    assert differences(project, _case(name)) == []


def test_a_converted_table_that_reads_its_own_rows_upgrades(project: Path) -> None:
    """8.10's convert wrote `right_newest_team_x = mart_dev.right_newest_team_x` in its logic,
    which the Upgrade took for a second meaning of the name, and stopped."""
    assert "right_newest_team_x = mart_dev." in FILES[
        "tables/mart_dev__right_newest_team_x/mart_dev__right_newest_team_x.ipynb"]
    code = code_of(project, "team_x.right_newest")
    assert "right_newest_team_x = right_newest_team_x" not in code
    assert code.count("right_newest_team_x = SavedTable(") == 1


# --- What settles it --------------------------------------------------------------------------


@pytest.mark.parametrize("name", FAULTS)
def test_the_call_makes_a_table_that_gives_its_scripts_rows(project: Path, name: str) -> None:
    file = _file_of(_dev(FAULTS[name][0]))
    printed = _run_the_call(_lines(project)[file], _query_of(name))
    if name == "own_rows":
        _read_dev_in_place_of_the_original(project, printed)
    found, _ = silent_differences(project, _case(name), printed)
    assert not found, "\n".join([*found, printed])
    assert not _is_wrong_yet(project, file)


def _is_code(line: str) -> bool:
    return line.startswith("    ")


def _is_wrong_yet(project: Path, file: str) -> bool:
    """Whether a check still says that the file doesn't do what its script does."""
    line = _lines(project).get(file, "")
    return bool(line) and MADE_AGAIN not in line


def _read_dev_in_place_of_the_original(project: Path, printed: str) -> None:
    """Do what convert prints of a table that reads an original for good, once its own rows
    are in dev."""
    old = re.search(r"in place of the line (from \S+ import .+?)(?:, a Table|:)", printed)[1]
    after = printed.partition(old)[2].partition(":\n")[2].splitlines()
    new = "\n".join(line.strip() for line in
                    itertools.takewhile(_is_code, after))
    path = project / _file_of(_dev("own_stage"))
    code = code_of(project, "team_x.own_stage")
    assert old in code
    assert new.startswith("from ")
    path.write_text(code.replace(old, new), encoding="utf-8")


def test_the_call_gives_what_the_older_one_was_given(project: Path) -> None:
    """Its database=, rename= and staging=, and two scripts where they are."""
    line = _lines(project)[_file_of("mart_dev.renamed")]
    assert 'files=["my jobs/first.hql", "my jobs/second.hql"]' in line
    assert 'database="team_x", rename={"team_x.asked": "renamed"}' in line
    assert 'staging={"team_x.asked_stage": "keep"}' in line
    _run_the_call(line, ByPlaceHive())
    assert not _is_wrong_yet(project, _file_of("mart_dev.renamed"))


def test_hive_given_as_text_is_read_from_the_batchs_own_folder(project: Path) -> None:
    line = _lines(project)[_file_of(_dev("as_text"))]
    assert f"{CONVERT}/as_text/scripts/hive.hql" in line
    assert "by position" in line


def test_a_line_in_the_file_says_it_is_right_as_it_is(project: Path) -> None:
    path = project / _file_of(_dev("doubles"))
    path.write_text(f"{path.read_text(encoding='utf-8')}\n{SETTLED}\n", encoding="utf-8")
    assert _file_of(_dev("doubles")) not in _lines(project)
    path.write_text(path.read_text(encoding="utf-8").replace(SETTLED, "RIGHT_AS_IT_IS = False"),
                    encoding="utf-8")
    assert _file_of(_dev("doubles")) in _lines(project)


@pytest.mark.parametrize(("table", "old", "new"), [
    ("doubles", "INSERT_INTO", "INSERT_OVERWRITE"),
    ("right_adds", "INSERT_INTO", "INSERT_OVERWRITE"),
    ("right_day", "INSERT_OVERWRITE", "INSERT_INTO"),
    ("spaced_day", "2026 - 09 - 24", "2026-10-01"),
    ("right_set", "2026-09-24", "2026-10-01"),
])
def test_your_own_edit_is_no_fault(project: Path, table: str, old: str, new: str) -> None:
    path = project / _file_of(_dev(table))
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    assert _file_of(_dev(table)) not in _lines(project)


def test_a_prod_copy_is_promoted_again_once_its_dev_table_is_right(project: Path) -> None:
    prod = _file_of("mart.doubles_team_x")
    line = _lines(project)[prod]
    assert "each run adds its rows again" in line
    assert 'project.table("mart_dev.doubles_team_x").promote()' in line
    assert "onboarding.convert" not in line
    _run_the_call(_lines(project)[_file_of(_dev("doubles"))], _query_of("doubles"))
    with contextlib.redirect_stdout(io.StringIO()):
        Project(project).table("mart_dev.doubles_team_x").promote()
    assert not _is_wrong_yet(project, prod)


def test_a_swap_mended_in_other_words_is_no_fault(project: Path) -> None:
    """The file reads the columns its script does, not those the older convert gave it."""
    path = project / _file_of(_dev("swapped"))
    text = path.read_text(encoding="utf-8")
    items = "runs.mins,\n            runs.job_id,"
    assert items in text
    mended = 'AS(runs.mins + 0, "job_id"),\n            AS(runs.job_id, "mins"),'
    text = text.replace(items, mended).replace("import SavedTable\n", "import AS, SavedTable\n")
    path.write_text(text, encoding="utf-8")
    assert differences(project, _case("swapped")) == []
    assert _file_of(_dev("swapped")) not in _lines(project)


def test_a_table_named_after_a_use_is_checked_and_made_again(project: Path) -> None:
    """8.10 read past the USE, so it named the table for the call's own Database."""
    file = _file_of("mart_dev.after_use_default")
    line = _lines(project)[file]
    assert re.search("adds its rows again.*after_use.hql line 2", line)
    assert 'rename={"team_x.after_use": "after_use_default"}' in line
    _run_the_call(line, _query_of("after_use"))
    assert not _is_wrong_yet(project, file)


def test_a_table_read_past_a_use_is_named(project: Path) -> None:
    file = _file_of(_dev("use_reads"))
    line = _lines(project)[file]
    assert "reads default.runs, where your script, at use_reads.hql line 3, reads raw." in line
    _run_the_call(line, _query_of("use_reads"))
    assert not _is_wrong_yet(project, file)


# --- What isn't checked -----------------------------------------------------------------------


def _archived(project: Path, relative: str) -> Path:
    [found] = project.glob(f"admin/removed/*-upgrade_9.0/{relative}")
    return found


def test_a_script_convert_now_refuses_leaves_its_table_unchecked(project: Path) -> None:
    line = _lines(project)[_file_of(_dev("refused"))]
    assert "wasn't checked" in line
    assert "refused.hql line 2" in line
    assert "refused.hql line 3" in line
    script = _archived(project, f"{CONVERT}/refused.hql")
    with pytest.raises(ValueError, match="line 3"):
        onboarding.convert("refused", file=str(script), query=_query_of("refused").query)


def test_a_table_whose_script_is_gone_or_changed_isnt_said_to_be_right(project: Path) -> None:
    _archived(project, f"{CONVERT}/right_day.hql").unlink()
    changed = _archived(project, f"{CONVERT}/right_adds.hql")
    changed.write_text("SELECT 1;\n", encoding="utf-8")
    shutil.rmtree(_archived(project, f"{CONVERT}/right_set"))
    lines = _lines(project)
    assert re.search(r"wasn't checked.*right_day\.hql, isn't where",
                     lines[_file_of(_dev("right_day"))])
    assert re.search(r"wasn't checked.*right_adds\.hql, has changed",
                     lines[_file_of(_dev("right_adds"))])
    assert re.search("wasn't checked.*the record of its batch",
                     lines[_file_of(_dev("right_set"))])


def test_two_tables_of_one_script_that_is_gone_are_one_line(project: Path) -> None:
    _archived(project, f"{CONVERT}/emptied_after.hql").unlink()
    files = [_file_of(_dev(name)) for name in IN_TURN["emptied_after"]]
    lines = [line for line in Project(project).check().lines if "emptied_after.hql" in line]
    assert len(lines) == 1, "\n".join(lines)
    assert [file for file in files if file not in lines[0]] == []


@pytest.mark.parametrize(("old", "new"), [
    ("", "ALTER TABLE team_x.right_day DROP IF EXISTS PARTITION (dt<'2026-09-23');\n"),
    ("WHERE dt='2026-09-24'", "WHERE dt='2026-09-24' AND mins > 1"),
])
def test_a_script_changed_since_isnt_the_one_it_was_converted_from(
        project: Path, old: str, new: str) -> None:
    script = _archived(project, f"{CONVERT}/right_day.hql")
    text = script.read_text(encoding="utf-8")
    script.write_text(text.replace(old, new) if old else text + new, encoding="utf-8")
    line = _lines(project)[_file_of(_dev("right_day"))]
    assert re.search(r"wasn't checked.*right_day\.hql, has changed", line)


def _waiting_line(root: Path, query: Callable[[str], pd.DataFrame] | None = None) -> str:
    """The one line of the tables whose columns' order no script says, or ""."""
    lines = [line for line in Project(root).check(query).lines
             if "nothing in this Project says their order" in line]
    assert len(lines) < 2
    return "".join(lines)


NO_CREATE = _file_of(_dev("no_create"))


def _described_as(*columns: str) -> tuple[ByPlaceHive, list[str]]:
    """A warehouse with the original of no_create, and each statement it is sent."""
    hive, sent = ByPlaceHive(), []
    listed = ", ".join(f"{column} BIGINT" for column in columns)
    hive.execute(f"CREATE TABLE team_x.no_create ({listed})")
    answer = hive.query

    def noted(statement: str) -> pd.DataFrame:
        sent.append(statement)
        return answer(statement)

    hive.query = noted
    return hive, sent


def test_tables_whose_order_no_script_says_are_one_line(project: Path) -> None:
    """Nothing in the Project says the order of its columns, which Hive fills by position."""
    second = _copy_of_no_create(project)
    line = _waiting_line(project)
    assert line.startswith("2 converted tables weren't checked")
    assert f"{NO_CREATE} and {second}" in line and "project.check(query)" in line
    assert NO_CREATE not in _lines(project)


def _copy_of_no_create(project: Path) -> str:
    """The table no_create again, as another batch of 8.10 made it; its file."""
    archive = next((project / "admin/removed").glob("*-upgrade_9.0"))
    held = [(path, path.relative_to(archive).as_posix())
            for path in archive.rglob("*no_create*")]
    for path, relative in sorted(held):
        target = archive / relative.replace("no_create", "no_order")
        if path.is_dir():
            shutil.copytree(path, target, dirs_exist_ok=True)
        elif not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    changed = [path for path in archive.rglob("*no_order*") if path.is_dir()]
    files = [path for folder in changed for path in folder.rglob("*") if path.is_file()]
    files += [path for path in archive.rglob("*no_order*") if path.is_file()]
    for path in dict.fromkeys(files):
        path.write_text(path.read_text(encoding="utf-8").replace("no_create", "no_order"),
                        encoding="utf-8")
    table = project / NO_CREATE
    second = NO_CREATE.replace("no_create", "no_order")
    (project / second).write_text(table.read_text(encoding="utf-8").replace(
        "no_create", "no_order"), encoding="utf-8")
    return second


def test_check_with_your_query_settles_a_table_whose_order_no_script_says(
        project: Path) -> None:
    """DESCRIBE says it is right: nothing is left to run or to compare, then or later."""
    hive, sent = _described_as("mins", "job_id")
    assert _waiting_line(project, hive.query) == ""
    assert sent.count("DESCRIBE team_x.no_create") == 1
    assert _waiting_line(project) == "" and NO_CREATE not in _lines(project)
    sent.clear()
    assert _waiting_line(project, hive.query) == ""
    assert "DESCRIBE team_x.no_create" not in sent


def test_check_with_your_query_names_a_table_filled_in_another_order(project: Path) -> None:
    hive, _ = _described_as("job_id", "mins")
    line = _lines(project, hive.query)[NO_CREATE]
    assert "by position" in line
    assert re.search(r"\n    job_id \| mins +\| job_id", line)
    assert _lines(project)[NO_CREATE] == line
    assert "its mins went to job_id" in _run_the_call(line, hive)
    assert not _is_wrong_yet(project, NO_CREATE) and _waiting_line(project) == ""


def test_an_original_describe_does_not_find_stays_in_the_one_line(project: Path) -> None:
    def stops(statement: str) -> NoReturn:
        raise ValueError("Table not found")

    line = _waiting_line(project, stops)
    assert "DESCRIBE gave none for team_x.no_create (ValueError: Table not found)" in line
    assert SETTLED in line


def test_an_original_whose_columns_no_longer_fit_is_said(project: Path) -> None:
    hive, _ = _described_as("job_id", "mins", "cost")
    assert re.search("wasn't checked.*job_id, mins and cost.*doesn't fit",
                     _lines(project, hive.query)[NO_CREATE])


def test_the_upgrade_and_a_check_with_no_query_send_nothing(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _write_the_frozen_project(root)
    printed = _upgrade(root)
    checklist = (root / "admin/upgrade_9.0.md").read_text(encoding="utf-8")
    assert checklist.count("nothing in this Project says their order") == 1
    assert "DESCRIBE team_x" not in printed + checklist
    assert not list((root / "admin/removed").glob("*/described.json"))


@pytest.mark.parametrize(("found", "is_named"), [
    ("give the same rows: 4 rows each.", False),
    ("give the same rows: 0 rows each.", True),
    ("give different rows.", True),
])
def test_an_older_compare_that_matched_tells_the_order(project: Path, found: str,
                                                       is_named: bool) -> None:
    """8.10's compare step matched each column with the original's of its name."""
    hive = _archived(project, "tables/mart_dev__no_create_team_x/conversion/in_dev.hql")
    hive.with_name("compare.md").write_text(
        f"## Every row\n\nThe Statement and the original {found}\n", encoding="utf-8")
    assert (NO_CREATE in _waiting_line(project)) == is_named


def test_a_table_its_script_renames_is_made_under_its_last_name(project: Path) -> None:
    file = _file_of(_dev("renamed_new"))
    line = _lines(project)[file]
    assert re.search(r"wasn't checked.*renamed_in\.hql line 5, its script renames "
                     r"team_x\.renamed_new to team_x\.renamed_in", line)
    with contextlib.redirect_stdout(io.StringIO()):
        _convert_as_said(line, _query_of("renamed_in"))
    assert (project / _file_of(_dev("renamed_in"))).is_file()
    (project / file).unlink()
    assert file not in _lines(project)


def _read_it_in(project: Path, relative: str, table: str) -> None:
    """Have a file of the Project read the table, a run as one made before 9 does, by name."""
    path = project / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if relative.startswith("scheduled_runs/"):
        cell = (f'def statements():\n    return [project.load("{table}").write()]\n')
        notebooks.write_notebook(path, [("code", cell)])
    else:
        path.write_text(f"from tables.{table} import {table.split('.')[1]}\n", encoding="utf-8")


def test_no_step_of_a_renamed_tables_line_leaves_a_run_without_its_table(project: Path) -> None:
    """The file is taken away last, by the call that names what still reads it, once each of
    those reads the new table."""
    old, new = _dev("renamed_new"), _dev("renamed_in")
    readers = ["scheduled_runs/nightly/nightly.ipynb", "building_blocks/longest_jobs.py"]
    for relative in readers:
        _read_it_in(project, relative, old)
    line = _lines(project)[_file_of(old)]
    assert "delete this file" not in line
    removes = re.escape(f'project.table("{old}").remove()')
    for relative in readers:
        assert re.search(rf"\bcreate\b.*\bwrite\b.*{re.escape(relative)}.*{removes}", line,
                         re.DOTALL), line

    hive = _query_of("renamed_in")
    with contextlib.redirect_stdout(io.StringIO()):
        _convert_as_said(line, hive)
        Project(project).table(new).create(hive.execute)
        Project(project).table(new).write(hive.execute)
        for relative in readers:
            _read_it_in(project, relative, new)
        Project(project).table(old).remove()
    assert not (project / _file_of(old)).exists()
    assert not [line for line in Project(project).check().lines if readers[0] in line]


def test_a_table_two_batches_may_have_made_is_unchecked(project: Path) -> None:
    """Both wrote the same Hive, so only the log says which wrote it last."""
    log = project / "admin/log.csv"
    log.write_text(log.read_text(encoding="utf-8").replace("same_twice", "another"),
                   encoding="utf-8")
    assert re.search("wasn't checked.*more than one batch",
                     _lines(project)[_file_of(_dev("same_twice"))])


def test_a_check_run_again_reads_only_what_changed(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = _lines(project)
    convert_reads, read = older_conversions.statements_to_convert, []

    def noted(call: str, scripts: list[tuple[str, str]], *more: object) -> object:
        read.append(scripts[0][0])
        return convert_reads(call, scripts, *more)

    monkeypatch.setattr(older_conversions, "statements_to_convert", noted)
    assert _lines(project) == first
    assert read == []
    path = project / _file_of(_dev("right_day"))
    path.write_text(path.read_text(encoding="utf-8").replace("2026-09-24", "2026-09-25"),
                    encoding="utf-8")
    assert _lines(project) == first
    assert set(read) == {"right_day.hql"}


def test_a_write_that_doesnt_build_isnt_said_to_be_right(project: Path) -> None:
    path = project / _file_of(_dev("right_day"))
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("runs.mins", "runs.gone"), encoding="utf-8")
    line = _lines(project)[_file_of(_dev("right_day"))]
    assert re.search("wasn't checked.*doesn't build", line)


@pytest.mark.parametrize("record", ["{", "[]", '{"originals": 3}'])
def test_a_damaged_record_stops_neither_the_check_nor_another_batch(
        project: Path, record: str) -> None:
    for name in ("right_day", "promote"):
        found = "promote/promoted.json" if name == "promote" else f"convert/{name}/written.json"
        _archived(project, f"admin/workflows/{found}").write_text(record, encoding="utf-8")
    lines = _lines(project)
    assert re.search("wasn't checked.*the record of its batch",
                     lines[_file_of(_dev("right_day"))])
    assert _file_of(_dev("doubles")) in lines


def test_whatever_stops_one_table_the_others_are_still_checked(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_stars = converting.write_stars_by_place

    def stops(pieces: list[converting.BatchStatement], *more: object) -> None:
        if pieces[0].table == "team_x.swapped":
            raise KeyError("job_id")
        write_stars(pieces, *more)

    monkeypatch.setattr(converting, "write_stars_by_place", stops)
    lines = _lines(project)
    assert re.search("wasn't checked.*KeyError", lines[_file_of(_dev("swapped"))])
    assert _file_of(_dev("doubles")) in lines


def test_the_check_changes_no_file(project: Path) -> None:
    before = tree_state(project)
    assert _lines(project)
    assert tree_state(project) == before


# --- The rows saved before --------------------------------------------------------------------


def _code_in(line: str, starts: str) -> str:
    """The lines to copy from the one that starts so."""
    lines = line.splitlines()
    first = [number for number, each in enumerate(lines)
             if each.startswith(f"    {starts}")][-1]
    return "\n".join(each.removeprefix("    ") for each in lines[first:])


def _run_in_the_workbench(project: Path, code: str, hive: ByPlaceHive | Warehouse,
                          monkeypatch: pytest.MonkeyPatch) -> str:
    """Run lines to copy after the workbench's first cell, which has these two names, and give
    what they printed."""
    monkeypatch.setitem(sys.modules, "warehouse", SimpleNamespace(execute=hive.execute))
    monkeypatch.setitem(sys.modules, "first_cell", SimpleNamespace(
        project=Project(project), query=hive.query))
    monkeypatch.syspath_prepend(project / "admin")
    (project / "admin/next_cell.py").write_text(
        f"from first_cell import project, query\n{code}\n", encoding="utf-8")
    monkeypatch.delitem(sys.modules, "next_cell", raising=False)
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        importlib.import_module("next_cell")
    return printed.getvalue()


def _rows_line(project: Path, name: str) -> str:
    """The line of a table made again, "" for none."""
    line = _lines(project).get(_file_of(name), "")
    assert not line or MADE_AGAIN in line, line
    return line


def _code_of_the_rows(line: str) -> str:
    starts = "from warehouse import execute"
    if "original = Table(" in line:
        starts = "from sqlglot_composer import FROM"
    if "project.new_scheduled_run(" in line:
        starts = "project.new_scheduled_run("
    return _code_in(line, starts)


# own_rows reads a table of its own script that is made again beside it: its line comes first.
@pytest.mark.parametrize("name", [name for name in FAULTS if name != "own_rows"])
def test_what_the_line_says_to_run_puts_the_saved_rows_right(
        project: Path, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two runs of the wrong table, then the call, then the code: the rows are the script's,
    and so they are after another run of each."""
    table = _dev(FAULTS[name][0])
    both = BothRuns(project, _case(name))
    for _ in range(2):
        both.run_once({}, "")
    assert both.what_differs("")
    both.ours.tables |= {original: copy.deepcopy(both.script_ran.tables[original])
                         for original in both.originals()}
    line = _lines(project)[_file_of(table)]
    assert "The rows already saved stay as they are until they are written again" in line
    # The file made again may give the table other columns, so only then is it said what to run.
    assert "that call prints what to run for them" in line
    assert "from warehouse import execute" not in line
    printed = _run_the_call(line, _query_of(name))
    rows_line = _rows_line(project, table)
    assert rows_line in printed
    both.tables = {dev: Project(project).table(dev) for dev in both.tables}
    _run_in_the_workbench(project, _code_of_the_rows(rows_line), both.ours, monkeypatch)
    if name == "emptied_after":  # Its original is empty between runs, so the next run fills it.
        assert both.ours.tables[table].rows == []
        both.tables[table].write(both.ours.execute)
    for dev in list(both.tables)[1:]:  # "Then write each table that reads it."
        both.tables[dev].write(both.ours.execute)
    if name == "emptied_after":  # convert says that write() doesn't empty it at the end.
        assert "write() doesn't" in printed
        both.ours.tables[table].rows = []
    assert both.what_differs("") == []
    assert _rows_line(project, table) == ""


# Each keeps rows of the writes before: a daily write mends its own day alone.
HISTORIES = ["day_again", "emptied_after", "replaces", "leaves_old"]


def test_the_copy_of_a_history_that_gained_a_column_gives_it_null(
        project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A column you add once the table is made again, before its rows are: its original hasn't
    got it, so the copy can't read it there."""
    both, table = _made_again_after_two_runs(project, "day_again")
    file = project / _file_of(table)
    text = file.read_text(encoding="utf-8")
    for old, new in {
        '        "mins": "bigint",\n': '        "mins": "bigint",\n        "note": "string",\n',
        "            runs.mins,\n": '            runs.mins, AS(runs.team, "note"),\n',
        "from sqlglot_composer import (\n": "from sqlglot_composer import (\n    AS,\n",
    }.items():
        assert text.count(old) == 1, text
        text = text.replace(old, new)
    file.write_text(text, encoding="utf-8")
    saved_tables.forget_written_modules([file])  # As a restarted notebook has.

    [line] = [each for each in Project(project).check(both.ours.query).lines
              if each.startswith(_file_of(table))]
    assert "add note" in line
    assert "admin.add_columns(" in line
    held = both.ours.tables[table]  # What that ALTER leaves: the oracle sends none.
    both.ours.tables[table] = Held({**held.data, "note": "string"}, held.partitions,
                                   [(*row[:-1], None, row[-1]) for row in held.rows])
    line = _lines(project, both.ours.query)[_file_of(table)]
    assert "team_x.day_again has no note, so the copy leaves it NULL" in line
    _run_in_the_workbench(project, _code_of_the_rows(line), both.ours, monkeypatch)
    original = both.ours.tables["team_x.day_again"].rows
    assert sorted(both.ours.tables[table].rows) == sorted(
        (job_id, mins, None, dt) for job_id, mins, dt in original)
    assert _file_of(table) not in _lines(project, both.ours.query)


def _made_again_after_two_runs(project: Path, name: str) -> tuple[BothRuns, str]:
    """A table and its script run twice each, then the table made again by its line's call."""
    both = BothRuns(project, _case(name))
    for _ in range(2):
        both.run_once({}, "")
    both.ours.tables |= {original: copy.deepcopy(both.script_ran.tables[original])
                         for original in both.originals()}
    table = _dev(FAULTS[name][0])
    _run_the_call(_lines(project)[_file_of(table)], _query_of(name))
    both.tables = {dev: Project(project).table(dev) for dev in both.tables}
    return both, table


@pytest.mark.parametrize("name", HISTORIES)
def test_a_daily_write_leaves_the_line_of_a_history_until_its_rows_are_mended(
        project: Path, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    both, table = _made_again_after_two_runs(project, name)
    line = _rows_line(project, table)
    assert ("this line stays until admin/log.csv holds the copy below, from "
            f"team_x.{name}: another write() doesn't end it") in line
    for _ in range(2):
        both.tables[table].write(both.ours.execute)
    assert _rows_line(project, table) == line
    _run_in_the_workbench(project, _code_of_the_rows(line), both.ours, monkeypatch)
    assert _rows_line(project, table) == ""
    original = both.ours.tables[f"team_x.{name}"].rows
    assert sorted(both.ours.tables[table].rows) == sorted(original)
    both.tables[table].write(both.ours.execute)
    assert _rows_line(project, table) == ""


@pytest.mark.parametrize("change", [
    ("FROM team_x.day_again AS day_again", "FROM team_x.day_again AS day_again WHERE dt > '1'"),
    ("PARTITION(dt)", "PARTITION(dt = '2026-09-23')"),
    ("INSERT OVERWRITE", "INSERT INTO"),
    ("FROM team_x.day_again", "FROM team_x.another"),
    ("SELECT", "SELECT (("),  # Hive no reader takes.
    ("TABLE mart_dev.day_again_team_x", "TABLE mart_dev.another"),
])
def test_only_the_whole_original_copied_over_a_history_ends_its_line(
        project: Path, change: tuple[str, str]) -> None:
    both, table = _made_again_after_two_runs(project, "day_again")
    copied = ("INSERT OVERWRITE TABLE mart_dev.day_again_team_x PARTITION(dt)\nSELECT\n"
              "  day_again.job_id,\n  day_again.mins,\n  day_again.dt\n"
              "FROM team_x.day_again AS day_again")
    assert change[0] in copied
    execute = project_log.logged_sends(project / _file_of(table), table, print)
    execute(copied.replace(*change))
    assert _rows_line(project, table)

    def stops(statement: str) -> NoReturn:
        raise RuntimeError("The warehouse lost a node.")

    with pytest.raises(RuntimeError):
        project_log.logged_sends(project / _file_of(table), table, stops)(copied)
    assert _rows_line(project, table)
    execute(copied)
    assert _rows_line(project, table) == ""


@pytest.mark.parametrize("name", ["day_again", "emptied_after"])
def test_a_history_with_no_original_is_named_until_it_is_emptied_and_written(
        project: Path, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    both, table = _made_again_after_two_runs(project, name)
    log = project / "admin/log.csv"
    log.write_text(log.read_text(encoding="utf-8").replace(
        f" Its original is team_x.{name}.", ""), encoding="utf-8")
    line = _rows_line(project, table)
    assert "names no table to copy the rows from" in line
    assert ("this line stays until admin/log.csv holds the emptying below, then a write of it: "
            "a write() alone doesn't end it") in line
    both.tables[table].write(both.ours.execute)
    assert _rows_line(project, table) == line
    # What may be refused stands first, before any row is taken out.
    code = _code_of_the_rows(line)
    assert code.startswith(f'project.new_scheduled_run("{name}_team_x")\n')
    _run_in_the_workbench(project, code, both.ours, monkeypatch)
    run = project / f"scheduled_runs/{name}_team_x/{name}_team_x.ipynb"
    assert run.is_file()
    assert _rows_line(project, table) == line  # Empty, with no day written yet.
    both.tables[table].write(both.ours.execute)
    assert _rows_line(project, table) == ""


def test_a_write_that_failed_leaves_the_line(project: Path) -> None:
    table = _dev("doubles")
    _run_the_call(_lines(project)[_file_of(table)], _query_of("doubles"))

    def stops(statement: str) -> NoReturn:
        raise RuntimeError("The warehouse lost a node.")

    with pytest.raises(RuntimeError):
        Project(project).table(table).write(stops)
    assert _rows_line(project, table)
    Project(project).table(table).write(print)
    assert _rows_line(project, table) == ""


def test_the_line_of_the_rows_goes_with_your_word_or_not_at_all(project: Path) -> None:
    """It stays when admin/removed/ is emptied, and goes once the file says it is right."""
    file = _file_of(_dev("doubles"))
    _run_the_call(_lines(project)[file], _query_of("doubles"))
    shutil.rmtree(project / "admin/removed")
    assert file in _lines(project)
    path = project / file
    path.write_text(f"{path.read_text(encoding='utf-8')}\n{SETTLED}\n", encoding="utf-8")
    assert file not in _lines(project)


def test_a_table_that_was_right_has_no_line_of_its_rows(project: Path) -> None:
    script = _archived(project, f"{CONVERT}/right_day.hql")
    with contextlib.redirect_stdout(io.StringIO()):
        onboarding.convert(
            "right_day", file=str(script), query=_query_of("right_day").query,
            overwrite=_overwrite(_file_of(_dev("right_day"))))
    assert _file_of(_dev("right_day")) not in _lines(project)


# --- What you recorded in the file ------------------------------------------------------------


def _with(project: Path, table: str, changes: dict[str, str], *, end: str = "") -> None:
    path = project / _file_of(_dev(table))
    text = path.read_text(encoding="utf-8")
    for old, new in changes.items():
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    path.write_text(text + end, encoding="utf-8")


def _said_of(printed: str, which: str) -> str:
    return "\n".join(line for line in printed.splitlines() if f": {which}: " in line)


def test_what_you_recorded_is_carried_into_the_file_made_again(project: Path) -> None:
    _with(project, "doubles", {
        "    key=None,": '    key=["job_id"],\n    compression="ZLIB",\n    purge=True,\n'
                         '    descriptions={"mins": "its minutes"},',
        "does_not_add_up=[],": 'does_not_add_up=["mins"],',
        "INSERT_INTO(doubles_team_x)": "INSERT_INTO(doubles_team_x, unproven_key=True)"})
    printed = _run_the_call(_lines(project)[_file_of(_dev("doubles"))], _query_of("doubles"))
    made = Project(project).table(_dev("doubles"))
    assert (made._key, made._does_not_add_up, made._compression, made._purge,
            made._descriptions) == (
        ["job_id"], ["mins"], "ZLIB", True, {"mins": "its minutes"})
    carried = _said_of(printed, "carried over from the file before")
    for each in ('key=["job_id"]', 'does_not_add_up=["mins"]', 'compression="ZLIB"',
                 "purge=True", 'descriptions={"mins": "its minutes"}'):
        assert each in carried
    assert "not carried over" not in printed
    assert "looks like its Key" not in printed
    # It can't show that the script's rows hold your Key, so it says where to check.
    assert "convert added 1 opt-out" in printed
    assert re.search(r"the file before is admin/removed/\S+-onboarding/tables/mart_dev/"
                     r"doubles_team_x\.py\.", printed)
    assert differences(project, _case("doubles")) == []


def test_what_no_longer_applies_is_said(project: Path) -> None:
    """WRITE says what write() does, and that is what changed; a column that is gone."""
    _with(project, "day_again", {
        "key=None,  # TODO: the columns that pick out one row, such as key=[\"job_id\"]":
            'key=["job_id", "dt"],',
        '        "dt": "string",': '        "note": "string",\n        "dt": "string",',
        "does_not_add_up=[],": 'does_not_add_up=["note"],'})
    printed = _run_the_call(_lines(project)[_file_of(_dev("day_again"))],
                            _query_of("day_again"))
    left = _said_of(printed, "not carried over")
    assert 'WRITE = "append", as the new write() is WRITE = "replace_partition"' in left
    assert 'does_not_add_up=["note"], as the new file has no column note' in left
    assert "the columns note string" in left
    assert 'key=["job_id", "dt"]' in _said_of(printed, "carried over from the file before")


def test_an_edit_of_the_logic_is_said_and_never_carried(project: Path) -> None:
    _with(project, "doubles", {'WHERE(equals(runs.dt, "2026-09-24"))':
                               'WHERE(equals(runs.dt, "2026-09-23"))'},
          end="\nlong_runs = doubles_team_x.mins\n")
    printed = _run_the_call(_lines(project)[_file_of(_dev("doubles"))], _query_of("doubles"))
    left = _said_of(printed, "not carried over")
    assert "the logic of the file before" in left and "copy your change" in left
    assert "your Aliases long_runs" in left
    assert "2026-09-23" not in (project / _file_of(_dev("doubles"))).read_text(encoding="utf-8")


def test_an_unchanged_file_is_said_to_have_no_edit(project: Path) -> None:
    printed = _run_the_call(_lines(project)[_file_of(_dev("doubles"))], _query_of("doubles"))
    assert "carried over" not in printed


def test_right_as_it_is_holds_for_a_file_that_writes_the_same(project: Path) -> None:
    """Said of write(), so it goes with the write() it was said of."""
    for table, is_carried in {"right_day": True, "doubles": False}.items():
        _with(project, table, {}, end=f"\n{SETTLED}\n")
        path = project / _file_of(_dev(table))
        script = _archived(project, f"{CONVERT}/{table}.hql")
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            onboarding.convert(table, file=str(script), query=_query_of(table).query,
                               overwrite=_overwrite(_file_of(_dev(table))))
        assert (SETTLED in path.read_text(encoding="utf-8")) == is_carried
        which = "carried over from the file before" if is_carried else "not carried over"
        assert SETTLED in _said_of(printed.getvalue(), which)


def test_the_way_out_of_a_refused_script_is_the_one_the_line_gives(project: Path) -> None:
    """Copy the script, change the copy as the line says, and run its call."""
    line = _lines(project)[_file_of(_dev("refused"))]
    copied = re.search(r"copy (\S+refused\.hql) to (admin/refused\.hql)", line)
    assert "says what to answer" not in line
    assert "convert the copy" in line
    text = (project / copied[1]).read_text(encoding="utf-8")
    first, _, rest = text.partition("INSERT INTO")
    (project / copied[2]).write_text(first + "INSERT OVERWRITE" + rest, encoding="utf-8")
    _run_the_call(line, _query_of("refused"))
    assert _rows_line(project, _dev("refused"))


def test_a_prod_copys_rows_wait_for_its_own_write(project: Path) -> None:
    prod, dev = "mart.doubles_team_x", _dev("doubles")
    _run_the_call(_lines(project)[_file_of(dev)], _query_of("doubles"))
    assert "is the prod copy" in _lines(project)[_file_of(prod)]
    with contextlib.redirect_stdout(io.StringIO()):
        Project(project).table(dev).promote()
    Project(project).table(dev).write(print)
    assert _rows_line(project, dev) == ""
    assert 'project.table("mart.doubles_team_x").write(execute)' in _rows_line(project, prod)
    Project(project).table(prod).write(print)
    assert _rows_line(project, prod) == ""


def test_the_line_of_a_swapped_table_says_both_sides(project: Path) -> None:
    line = _lines(project)[_file_of(_dev("swapped"))]
    assert ("    column | your script puts | this file puts\n"
            "    job_id | mins             | job_id\n"
            "    mins   | job_id           | mins\n") in line
    assert "the original, team_x.swapped, holds what your script puts there" in line


# --- A right table whose columns are being changed --------------------------------------------


def _accept_its_decisions(project: Path, name: str) -> None:
    """Accept each value convert proposed for a table, by deleting its TODO comment."""
    path = project / _file_of(name)
    path.write_text(re.sub(r" *# TODO: .*", "", path.read_text(encoding="utf-8")),
                    encoding="utf-8")


def _lines_about(project: Path, name: str) -> list[str]:
    return [line for line in Project(project).check().lines
            if line.startswith(_file_of(name))]


def test_a_table_renamed_but_for_its_select_is_named_for_that_alone(project: Path) -> None:
    """Making it again from its script, or silencing its check for good, isn't what it needs."""
    name = _dev("right_day")
    _accept_its_decisions(project, name)
    assert _lines_about(project, name) == []
    with contextlib.redirect_stdout(io.StringIO()):
        Project(project).table(name).change(lambda hive: None, rename={"mins": "minutes"})
    [line] = _lines_about(project, name)
    assert "its write() doesn't build" in line
    assert "minutes" in line
    assert SETTLED not in line
    assert "onboarding.convert(" not in line


def test_a_table_a_column_change_waits_on_is_not_said_to_be_unchecked(project: Path) -> None:
    """The change's own lines come first, and say what to do."""
    name = _dev("right_day")
    _accept_its_decisions(project, name)
    with contextlib.redirect_stdout(io.StringIO()):
        change = Project(project).change_column("cost", "bigint", from_table=name, to=name)
        change.run(lambda hive: pd.DataFrame(), lambda hive: None, days=["2026-09-24"],
                   same_rows_each_day=[name])
    said = Project(project).check().lines
    assert said[0].startswith("Column cost still waits.")
    about_the_table = [line for line in said if line.startswith(_file_of(name))]
    assert not [line for line in about_the_table if SETTLED in line]
