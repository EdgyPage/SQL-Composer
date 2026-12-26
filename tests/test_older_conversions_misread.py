"""Tables an older convert made of Hive it misread, named and put right (toolbox-9-build
ticket 94).

`converted_by_8_10/misread.json` holds the files of one Project Toolbox 8.10 made, as
`test_older_conversions.py`'s does: `project.start()`, then a `project.convert` for each script
in it, with a `query` that answers DESCRIBE for the tables of `CREATES` and `MADE`, and its
Decisions answered. 8.10 got each script wrong that isn't `right_...`, and said nothing; most
often its `in_dev.hql` has the script's words and only the notebook lost them.
`test_convert_misreads.py` holds what convert makes of such a script now.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pandas as pd
import pytest
import test_older_conversions as older
from conftest import project_on_the_path
from converted_scripts import BothRuns, Case, one_file
from sqlglot_checks.by_place_hive import ByPlaceHive

from sqlglot_composer import Project

FROZEN = Path(__file__).parent / "converted_by_8_10" / "misread.json"
FILES: dict[str, str] = json.loads(FROZEN.read_text(encoding="utf-8"))

# The table each script writes, there before it.
CREATES = {
    "cut_day": "(day STRING, n BIGINT)",
    "cut_whole": "(day STRING, amount BIGINT)",
    "in_brackets": "(order_id BIGINT, twenties BIGINT)",
    "open_run": "(day STRING, run_id BIGINT)",
    "first_six": "(run_id BIGINT, status STRING)",
    "last_amount": "(order_id BIGINT, day STRING, amount_so_far BIGINT)",
    "held_back": "(order_id BIGINT, held DECIMAL(12,2))",
    "long_number": "(order_id BIGINT, ref DECIMAL(20,2))",
    "named_twice": "(order_id BIGINT, region_name STRING)",
    "version_twice": "(order_id BIGINT, version STRING)",
    "missing": "(region STRING)",
    "in_both": "(region STRING)",
    "right_text": "(order_text STRING, day STRING)",
    "right_nulls": "(run_id BIGINT, rn BIGINT)",
    "right_last": "(order_id BIGINT, last_amount BIGINT)",
    "right_numbers": "(order_id BIGINT, minutes BIGINT, half DOUBLE)",
    "right_case": "(order_id BIGINT, region_name STRING)",
    "right_except": "(region STRING)",
    "right_brackets": "(order_id BIGINT, tens BIGINT)",
    "right_cast": "(order_text STRING, day STRING, team STRING, region VARCHAR(2))",
    "right_modulo": "(order_id BIGINT, due BIGINT)",
    "cut_id": "(order_text STRING)",
    "cut_distinct": "(day VARCHAR(10))",
    "cut_union": "(day VARCHAR(10))",
    "cut_after_star":
        "(region_id BIGINT, code VARCHAR(3), full_name STRING, short_name STRING)",
    "right_parts": "(month STRING, period STRING, order_ref STRING)",
    "kpis": "(metric STRING, value DECIMAL(18,4))",
    "right_kpis": "(metric STRING, value DECIMAL(18,4))",
}
# What DESCRIBE gives of the table a CREATE ... AS made: 1.5 is a decimal(2,1) in Hive 3.
MADE = {
    "right_fee": "(order_id BIGINT, fee DECIMAL(2,1), amount BIGINT)",
    "right_sums": "(order_id BIGINT, off DECIMAL(2,1), kept DECIMAL(3,2), share DECIMAL(5,2))",
    "rates": "(order_id BIGINT, rate DECIMAL(3,3))",
    "rates_listed": "(team_id INT, rate DECIMAL(3,3))",
    "narrow_union": "(order_id BIGINT, price DECIMAL(12,4))",
}
# Each table 8.10 got wrong, and the piece of its script its line must name.
FAULTS = {
    "cut_day": r"VARCHAR\(10\)",
    "cut_whole": r"CHAR\(10\)",
    "in_brackets": "bracket",
    "open_run": "NULLS FIRST",
    "first_six": "NULLS LAST",
    "last_amount": "LAST_VALUE",
    "held_back": r"1 - 0\.9",
    "named_twice": "'N'",
    "version_twice": r"1\.0",
    "missing": "EXCEPT ALL",
    "in_both": "INTERSECT ALL",
    # Repeats are taken out before the VARCHAR(10) column cuts what is saved in it.
    "cut_distinct": r"VARCHAR\(10\)",
    "cut_union": r"VARCHAR\(10\)",
    # After a *, which fills several columns, one of them a VARCHAR(3).
    "cut_after_star": r"VARCHAR\(3\)",
}
# Wrong too, though the oracle can't show it: a float holds neither number, and a query alone
# writes no original to hold beside its table. No order here has an id of 20 characters, a
# bigint's longest, but one may. The oracle gives a UNION ALL's values no one type.
NAMED_ALONE = {"long_number": r"90000000000000000\.25", "query_cut": r"VARCHAR\(10\)",
               "cut_id": r"VARCHAR\(19\), which cuts one longer than 19 letters",
               # Beside 0.0125, a decimal(4,4), Hive's UNION ALL makes a count NULL.
               "kpis": r"UNION ALL, where Hive gives value one type for bigint and "
                       r"decimal\(4,4\)",
               "narrow_union": r"price is a decimal\(10,2\) here and a decimal\(12,4\) there"}
# Wrong where DESCRIBE says so: a rate picked from numbers typed with a point is a decimal in
# Hive, and 8.10 saved it as a double, so 11.00 * 0.015 rounds to 0.16 in place of 0.17.
A_DOUBLE_HERE = r"rate is a double here and a decimal\(3,3\) there"
NAMED_WITH_QUERY = {"rates": A_DOUBLE_HERE, "rates_listed": A_DOUBLE_HERE}
RIGHT = [name for name in CREATES if name.startswith("right_")]


@pytest.fixture(scope="module")
def upgraded(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The 8.10 Project, upgraded once: each test takes a copy."""
    root = tmp_path_factory.mktemp("misread_by_8_10") / "project"
    older._write_the_frozen_project(root, FILES)
    older._upgrade(root)
    return root


@pytest.fixture
def misread(upgraded: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    root = shutil.copytree(upgraded, tmp_path / "project")
    monkeypatch.chdir(root / "admin")
    with project_on_the_path(root, older.PROJECT_MODULES):
        yield root


def _case(name: str) -> Case:
    return one_file(f"CREATE TABLE team_x.{name} {CREATES[name]};",
                    FILES[f"{older.CONVERT}/{name}.hql"], written_in_turn=(older._dev(name),))


def _warehouse() -> ByPlaceHive:
    """A Hive that holds the originals, with no rows: what DESCRIBE is asked of."""
    hive = ByPlaceHive()
    for name, columns in {**CREATES, **MADE}.items():
        hive.execute(f"CREATE TABLE team_x.{name} {columns}")
    return hive


def _short(file: str) -> str:
    return Path(file).stem.removesuffix("_team_x")


def _lines(root: Path, query: Callable[[str], pd.DataFrame] | None = None) -> dict[str, str]:
    """Each line of project.check() on a converted table, by its short name."""
    return {_short(file): line for file, line in older._lines(root, query).items()}


# --- What is named ----------------------------------------------------------------------------


@pytest.mark.parametrize("name", [*FAULTS, *NAMED_ALONE])
def test_check_names_each_table_made_of_hive_an_older_convert_misread(
        misread: Path, name: str) -> None:
    line = _lines(misread)[name]
    assert "doesn't do what the script an older Toolbox converted it from does" in line
    assert re.search((FAULTS | NAMED_ALONE)[name], line, re.DOTALL), line
    assert line.count("onboarding.convert(") == 1


def test_check_with_your_query_names_no_right_table(misread: Path) -> None:
    lines = _lines(misread, _warehouse().query)
    assert set(lines) == {*FAULTS, *NAMED_ALONE, *NAMED_WITH_QUERY}
    for name, said in NAMED_WITH_QUERY.items():
        assert re.search(said, lines[name])


def test_a_rate_whose_type_no_script_tells_is_named_as_one_to_ask_your_query_for(
        misread: Path) -> None:
    lines = _checked(misread)
    for name in NAMED_WITH_QUERY:
        assert name not in _lines(misread)
        assert any(f"/{name}_team_x" in line and "DESCRIBE" in line for line in lines)


@pytest.mark.parametrize("name", NAMED_WITH_QUERY)
def test_a_rate_made_again_has_the_type_its_original_has(misread: Path, name: str) -> None:
    printed = older._run_the_call(_lines(misread, _warehouse().query)[name], _warehouse())
    assert "COLUMN_" not in printed  # No Decision on a type.
    text = (misread / older._file_of(older._dev(name))).read_text(encoding="utf-8")
    assert '"rate": "decimal(3,3)"' in text


def test_check_quotes_a_modulo_with_the_brackets_it_is_sent_with(misread: Path) -> None:
    """sqlglot writes brackets round a % itself, so none are missing."""
    assert not [line for line in _checked(misread)
                if "right_modulo" in line and "has no brackets round its text" in line]


def test_the_checklist_holds_each_of_those_lines(misread: Path) -> None:
    checklist = (misread / "admin/upgrade_9.0.md").read_text(encoding="utf-8")
    to_do = checklist.partition("## For you to do")[2]
    lines = _lines(misread)
    assert {*FAULTS, *NAMED_ALONE} <= set(lines)
    assert [to_do.count(f"- [ ] {line}") for line in lines.values()] == [1] * len(lines)


@pytest.mark.parametrize("asks", [False, True], ids=["no_query", "your_query"])
def test_a_number_typed_with_a_point_isnt_said_to_be_a_double_there(misread: Path, asks: bool
                                                                    ) -> None:
    """1.5 AS fee: the original's fee is a decimal(2,1), as the file has it, and only DESCRIBE
    tells."""
    lines = Project(misread).check(_warehouse().query if asks else None).lines
    assert not [line for line in lines if "fee is a decimal(2,1) here" in line]


def _with_fee_as(root: Path, before: str, now: str) -> None:
    """right_fee's file, its fee of another type."""
    file = root / older._file_of(older._dev("right_fee"))
    text = file.read_text(encoding="utf-8")
    assert text.count(f'"fee": "{before}"') == 1
    file.write_text(text.replace(f'"fee": "{before}"', f'"fee": "{now}"'), encoding="utf-8")


def test_a_type_that_cuts_the_number_typed_is_held_beside_what_describe_gives(misread: Path
                                                                              ) -> None:
    """The query's own type for 1.5 is a guess, so the original is asked."""
    _with_fee_as(misread, "decimal(2,1)", "int")
    assert "right_fee" not in _lines(misread)
    assert any("right_fee" in line and "DESCRIBE" in line for line in _checked(misread))
    line = _lines(misread, _warehouse().query)["right_fee"]
    assert "fee is an int here and a decimal(2,1) there" in line


@pytest.mark.parametrize(("there", "is_named"), [
    ("INT", True), ("STRING", True), ("DECIMAL(10,2)", False), ("DOUBLE", False)])
def test_a_number_typed_is_held_beside_the_originals_type_once_told(
        misread: Path, there: str, is_named: bool) -> None:
    """An int holds 1 where the file holds 1.5; a decimal(10,2) and a double hold 1.5 too."""
    hive = ByPlaceHive()
    hive.execute(f"CREATE TABLE team_x.right_fee (order_id BIGINT, fee {there}, amount BIGINT)")
    _with_fee_as(misread, "decimal(2,1)", "int")
    Project(misread).check(hive.query)  # which keeps what DESCRIBE gives
    _with_fee_as(misread, "int", "decimal(2,1)")
    line = _lines(misread).get("right_fee", "")
    assert ("fee is a decimal(2,1) here" in line) == is_named
    assert bool(line) == is_named


def test_a_compare_of_8_10_that_passed_doesnt_hide_a_cast_that_cuts_nothing(misread: Path
                                                                          ) -> None:
    """It sent the query with the same cast, so both sides were wrong alike."""
    [hive] = misread.glob("admin/removed/*/tables/mart_dev__query_cut/conversion/in_dev.hql")
    hive.with_name("compare.md").write_text(
        "## Every row\n\nThe Statement and the original give the same rows: 6 rows each.\n",
        encoding="utf-8")
    assert "VARCHAR(10)" in _lines(misread)["query_cut"]


@pytest.mark.parametrize("name", FAULTS)
def test_the_named_table_does_give_other_rows_than_its_script(misread: Path, name: str) -> None:
    both = BothRuns(misread, _case(name))
    both.run_once({}, "")
    assert both.what_differs("")


@pytest.mark.parametrize("name", RIGHT)
def test_a_table_that_isnt_named_gives_its_scripts_rows(misread: Path, name: str) -> None:
    both = BothRuns(misread, _case(name))
    both.run_once({}, "")
    assert both.what_differs("") == []


# --- What each line says to run ---------------------------------------------------------------


@pytest.mark.parametrize("name", FAULTS)
def test_the_lines_done_as_printed_give_the_scripts_rows(
        misread: Path, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """After two nights of each: the call, your word on a query kept whole as Hive, then the
    code for the rows. And so after the next night."""
    dev = older._dev(name)
    both = BothRuns(misread, _case(name))
    for _ in range(2):
        both.run_once({}, "")
    both.ours.tables |= {original: copy.deepcopy(both.script_ran.tables[original])
                         for original in both.originals()}
    printed = older._run_the_call(_lines(misread, both.ours.query)[name], both.ours)
    if "waits on you" in printed:
        assert "REVIEWED" in printed
        Project(misread).write_decision(dev, "REVIEWED", True)

    line = _lines(misread, both.ours.query)[name]
    assert older.MADE_AGAIN in line
    older._run_in_the_workbench(misread, older._code_of_the_rows(line), both.ours, monkeypatch)
    assert both.what_differs("") == []
    assert name not in _lines(misread, both.ours.query)
    both.tables = {dev: Project(misread).table(dev)}
    both.run_once({}, "")
    assert both.what_differs("") == []


# --- A script that isn't where 8.10 read it ---------------------------------------------------

INBOX = "inbox/this week"


def _read_from_an_inbox(root: Path, names: list[str]) -> Path:
    """Have the batches of these scripts say 8.10 read them in a folder outside the Project, as
    it did for one given by its path, and move them there."""
    inbox = root.parent / INBOX
    inbox.mkdir(parents=True)
    for name in names:
        script = older._archived(root, f"{older.CONVERT}/{name}.hql")
        listed = script.parent / name / "batch.md"
        text = listed.read_text(encoding="utf-8")
        said = f"{older.CONVERT}/{name}.hql"
        assert text.count(said) == 1
        listed.write_text(text.replace(said, f"{inbox.as_posix()}/{name}.hql"),
                          encoding="utf-8")
        script.rename(inbox / script.name)
    return inbox


def _checked(root: Path) -> list[str]:
    return list(Project(root).check().lines)


def test_tables_whose_scripts_folder_is_gone_are_one_line_with_its_path(misread: Path) -> None:
    names = ["cut_day", "right_case", "missing"]
    inbox = _read_from_an_inbox(misread, names)
    assert "right_case" not in _lines(misread)
    inbox.rename(inbox.with_name("tidied away"))

    files = [older._file_of(older._dev(name)) for name in names]
    [line] = [line for line in _checked(misread) if any(file in line for file in files)]
    assert [file for file in files if file not in line] == []
    assert inbox.as_posix() in line
    assert "put" in line and "back there" in line
    assert "project.check() again" in line


def test_the_script_put_back_as_the_line_says_has_the_table_checked(misread: Path) -> None:
    inbox = _read_from_an_inbox(misread, ["cut_day"])
    away = inbox.rename(inbox.with_name("tidied away"))
    line = _lines(misread)["cut_day"]
    assert "wasn't checked" in line
    assert f"{inbox.as_posix()}/cut_day.hql" in line
    [scripts] = set(re.findall(r"admin/removed/\S+/cut_day/scripts/", line))

    (misread / scripts).mkdir()
    shutil.copy(away / "cut_day.hql", misread / scripts)
    assert "VARCHAR(10)" in _lines(misread)["cut_day"]

    shutil.rmtree(misread / scripts)
    away.rename(inbox)
    assert "VARCHAR(10)" in _lines(misread)["cut_day"]
