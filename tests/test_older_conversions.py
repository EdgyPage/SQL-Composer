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
import io
import json
import re
import shutil
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NoReturn

import pandas as pd
import pytest
from conftest import project_on_the_path, tree_state
from converted_scripts import Case, code_of, differences, silent_differences
from sqlglot_checks.by_place_hive import ByPlaceHive

from sqlglot_composer import Project, onboarding
from sqlglot_composer.onboarding import older_conversions

FROZEN = Path(__file__).parent / "converted_by_8_10" / "project.json"
FILES: dict[str, str] = json.loads(FROZEN.read_text(encoding="utf-8"))
CONVERT = "admin/workflows/convert"
PROJECT_MODULES = ("references", "tables", "building_blocks", "warehouse")
SETTLED = "RIGHT_AS_IT_IS = True"

# Each script, the table 8.10 got wrong in it, and what its line must say.
FAULTS = {
    "doubles": ("doubles", "each run adds its rows again.*empties the table first.*line 1"),
    "day_again": ("day_again", "each run adds its rows again.*their Partition first.*line 2"),
    "emptied_after": ("emptied_after", "each run adds its rows again.*after it.*line 5"),
    "replaces": ("replaces", "each run replaces the rows.*adds to them"),
    "leaves": ("leaves", "keeps rows your script takes out.*every Partition"),
    "leaves_old": ("leaves_old", "keeps rows your script takes out.*dt < '2026-09-23'"),
    "swapped": ("swapped", "by position.*its mins went to job_id"),
    "swapped_union": ("swapped_union", "by position.*branch 2.*its mins went to job_id"),
    "own_rows": ("own_stage", r"reads team_x\.own_rows, the original, for good"),
    "one_day": ("one_day", "hivevar:d the value 2026-09-23 everywhere.*line 6.*2026-09-24"),
    "spaced_day": ("spaced_day", "sets d to 2026 - 09 - 24, where your script sets 2026-09-24"),
    "taken_out": ("taken_out", "saves the rows of the write at taken_out.hql line 3"),
    "read_early": ("read_early", r"rows mart_dev\.stage_team_x holds once your whole script"),
    # Two columns of one name, from two tables.
    "swapped_join": ("swapped_join", "its refund went to amount and its amount went to refund"),
    # Another branch gives each column the value this one should.
    "swapped_branch": ("swapped_branch", "in branch 2.*its mins went to job_id"),
    "swapped_inside": ("swapped_inside", "in branch 2.*its mins went to job_id"),
    # A star, of a table and of a query.
    "swapped_star": ("swapped_star", "its job_id went to job_name"),
    "swapped_inner": ("swapped_inner", "its mins went to job_id"),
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


def _write_the_frozen_project(root: Path) -> None:
    for relative, text in FILES.items():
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
    call = ast.parse(line.splitlines()[-1].strip(), mode="eval").body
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
    assert re.search(said, line), line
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
    assert file not in _lines(project)


def _read_dev_in_place_of_the_original(project: Path, printed: str) -> None:
    """Do what convert prints of a table that reads an original for good, once its own rows
    are in dev."""
    old = re.search(r"in place of the line (from \S+ import .+?)(?:, a Table|:)", printed)[1]
    new = "\n".join(line.strip() for line in
                    printed.partition(old)[2].partition(":\n")[2].splitlines()
                    if line.startswith("    "))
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
    assert _file_of("mart_dev.renamed") not in _lines(project)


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
    assert prod not in _lines(project)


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
    assert file not in _lines(project)


def test_a_table_read_past_a_use_is_named(project: Path) -> None:
    file = _file_of(_dev("use_reads"))
    line = _lines(project)[file]
    assert "reads default.runs, where your script, at use_reads.hql line 3, reads raw." in line
    _run_the_call(line, _query_of("use_reads"))
    assert file not in _lines(project)


# --- What isn't checked -----------------------------------------------------------------------


def _archived(project: Path, relative: str) -> Path:
    [found] = project.glob(f"admin/removed/*-upgrade_9.0/{relative}")
    return found


def test_a_script_convert_now_refuses_leaves_its_table_unchecked(project: Path) -> None:
    line = _lines(project)[_file_of(_dev("refused"))]
    assert "wasn't checked" in line
    assert "refused.hql line 2" in line
    assert "refused.hql line 3" in line
    with pytest.raises(ValueError, match="line 3"):
        _convert_as_said(line, _query_of("refused"))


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
    assert "by position" in line and "its mins went to job_id" in line
    assert _lines(project)[NO_CREATE] == line
    assert "its mins went to job_id" in _run_the_call(line, hive)
    assert NO_CREATE not in _lines(project) and _waiting_line(project) == ""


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
    def stops(moves: list[tuple[int, str, str]]) -> NoReturn:
        raise KeyError(moves[0][1])

    monkeypatch.setattr(older_conversions, "moves_in_words", stops)
    lines = _lines(project)
    assert re.search("wasn't checked.*KeyError", lines[_file_of(_dev("swapped"))])
    assert _file_of(_dev("doubles")) in lines


def test_the_check_changes_no_file(project: Path) -> None:
    before = tree_state(project)
    assert _lines(project)
    assert tree_state(project) == before
