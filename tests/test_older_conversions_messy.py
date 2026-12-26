"""What the Upgrade says of a table an older convert made, done as it is printed
(toolbox-9-build ticket 87).

`converted_by_8_10/messy.json` holds the files of one Project Toolbox 8.10 made, as
`test_older_conversions.py`'s does: `project.start()`, a `project.convert` for each script in
it, with a `query` that answers DESCRIBE for the tables of `CREATES`, its Decisions answered,
and three tables promoted. The scripts are those of testers who converted 156 with 8.10,
upgraded and compared the rows, over this suite's own tables; ticket 90 added the three whose
names hold `staged`, converted by 8.10 in the same Project. Each printed line is run by a
test as it is printed, for each kind of table it can be printed for, and gives the script's
rows.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
import test_convert as hive_conversion
import test_older_conversions as older
from conftest import project_on_the_path
from converted_scripts import (
    BothRuns, Case, code_of, convert, one_file, silent_differences,
)
from sqlglot_checks.by_place_hive import ByPlaceHive

from sqlglot_composer import Project, onboarding

FROZEN = Path(__file__).parent / "converted_by_8_10" / "messy.json"
FILES: dict[str, str] = json.loads(FROZEN.read_text(encoding="utf-8"))

# The table each script writes, there before it. What a CREATE ... AS or a query makes has none.
BY_DAY = "PARTITIONED BY (dt STRING)"
CREATES = {
    "keyed_day": f"(region STRING, amount BIGINT, n BIGINT) {BY_DAY}",
    "other_order": "(label STRING, region STRING, n BIGINT)",
    "other_order_day": f"(label STRING, region STRING) {BY_DAY}",
    "cents": "(region STRING, gross DOUBLE, most DECIMAL(10,2))",
    "cents_day": f"(region STRING, gross DOUBLE) {BY_DAY}",
    "year_whole": "(job_id BIGINT, y INT)",
    "two_days": f"(run_id BIGINT, cost BIGINT) {BY_DAY}",
    "shared_from": f"(run_id BIGINT, team STRING) {BY_DAY}",
    "set_twice": "(run_id BIGINT, cost BIGINT)",
    "listed": "(job_id BIGINT, team STRING, cost BIGINT)",
    "counted": "(region STRING, big BIGINT)",
    "right_money": "(region STRING, amount BIGINT, runs DOUBLE)",
    "staged_days": "(region STRING, more BIGINT)",
    "staged_whole": "(region STRING, amount BIGINT)",
    "right_staged": "(region STRING, amount BIGINT)",
}
# What DESCRIBE gives of the table a CREATE ... AS made: its query's own types.
MADE = {"made_whole": f"(run_id BIGINT, cost BIGINT) {BY_DAY}",
        "stacked_types": "(job_id BIGINT, share DOUBLE)"}
# Each table to make again, and what its line must say.
FAULTS = {
    "keyed_day": "each run adds its rows again.*their Partition first",
    "other_order": r"by position.*\n    label  \| region",
    "other_order_day": "each run adds its rows again.*their Partition first",
    "cents": r"gross is an int here and a double there; most is an int here and a decimal",
    "cents_day": "gross is an int here and a double there",
    "year_whole": "y is a tinyint here and an int there",
    "set_twice": "gives hivevar:day_before the value 2026-09-24, where your script gives it "
                 "2026-09-23",
    # A staging table folded into its reader, which follows the variable's last value.
    "staged_days": "gives hivevar:run_day the value 2026-09-24.*line 2.*2026-09-23",
    "staged_whole": "gives ver the value 2.*line 2.*the value 1",
    "stacked_types": "share is an int here and a double there",
    "listed": "has no team, which the original, team_x.listed, has",
    "shared_from": "wasn't checked.*its write\\(\\) doesn't build",
}
# Those whose warehouse table has other columns than the file made again: it is dropped first.
OTHER_COLUMNS = {"other_order", "other_order_day", "cents", "cents_day", "year_whole",
                 "stacked_types", "listed"}


@pytest.fixture(scope="module")
def upgraded(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The 8.10 Project, upgraded once: each test takes a copy."""
    root = tmp_path_factory.mktemp("messy_by_8_10") / "project"
    older._write_the_frozen_project(root, FILES)
    older._upgrade(root)
    return root


@pytest.fixture
def messy(upgraded: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    root = shutil.copytree(upgraded, tmp_path / "project")
    monkeypatch.chdir(root / "admin")
    with project_on_the_path(root, older.PROJECT_MODULES):
        yield root


project = hive_conversion.project


def _script(name: str) -> str:
    return FILES[f"{older.CONVERT}/{name}.hql"]


def _case(name: str) -> Case:
    before = f"CREATE TABLE team_x.{name} {CREATES[name]};" if name in CREATES else ""
    return one_file(before, _script(name), written_in_turn=(older._dev(name),))


def _warehouse(*names: str) -> ByPlaceHive:
    """A Hive that holds the originals, with no rows: what DESCRIBE is asked of."""
    hive = ByPlaceHive()
    for name in names or [*CREATES, *MADE]:
        hive.execute(f"CREATE TABLE team_x.{name} {(CREATES | MADE)[name]}")
    return hive


def _lines(root: Path, hive: ByPlaceHive | None = None) -> dict[str, str]:
    """Each line of project.check(query) on a converted table, by its short name."""
    lines = older._lines(root, (hive or _warehouse()).query)
    return {Path(file).stem.removesuffix("_team_x") + (" in prod" if "/mart/" in file else ""):
            line for file, line in lines.items()}


def _after_two_nights(root: Path, name: str) -> BothRuns:
    """The script and the table 8.10 made of it, run twice each, in one warehouse."""
    both = BothRuns(root, _case(name), other_columns=True)
    if older._dev(name) not in both.ours.tables:
        with contextlib.redirect_stdout(io.StringIO()):
            both.tables[older._dev(name)].create(both.ours.execute)
    for _ in range(2):
        with contextlib.suppress(ValueError):  # One 8.10 gave a write() that never built.
            both.run_once({}, "")
    both.script_ran.execute(_script(name))
    original = f"team_x.{name}"
    both.ours.tables[original] = both.script_ran.tables[original]
    if name in MADE:  # What DESCRIBE gives of a table the oracle made of a query.
        typed = _warehouse(name).tables[original]
        both.ours.tables[original].data = typed.data
        both.ours.tables[original].partitions = typed.partitions
    return both


def _rows(hive: ByPlaceHive, table: str) -> tuple[list[str], list[tuple[str, ...]]]:
    held = hive.tables[table]
    return list(held.columns), sorted(tuple(map(str, row)) for row in held.rows)


def _run_the_code(root: Path, line: str, hive: ByPlaceHive, monkeypatch: pytest.MonkeyPatch
                  ) -> None:
    older._run_in_the_workbench(root, older._code_of_the_rows(line), hive, monkeypatch)


# --- What is said ----------------------------------------------------------------------------


def test_check_with_your_query_names_each_wrong_table_and_no_right_one(messy: Path) -> None:
    lines = _lines(messy)
    for name, said in FAULTS.items():
        assert re.search(said, lines[name], re.DOTALL), lines[name]
        assert lines[name].count("onboarding.convert(") == 1
    notes = {"two_days", "counted"}
    in_prod = {f"{name} in prod" for name in ("keyed_day", "other_order_day", "cents")}
    assert set(lines) == {*FAULTS, *notes, *in_prod, "query_cents"}
    for name in notes:
        assert "does what its script does, but for what follows" in lines[name]
        assert "onboarding.convert(" not in lines[name]
    # A query alone has no original to ask of.
    assert "gross is an int here and a double there" in lines["query_cents"]
    assert "than your query gives" in lines["query_cents"]


def test_with_no_query_a_type_only_the_warehouse_tells_waits(messy: Path) -> None:
    """The script alone tells a sum of whole numbers rounded is a double; not what the table
    it fills holds."""
    [waiting] = [line for line in Project(messy).check().lines if "nothing in this Pro" in line]
    for name in ("cents", "cents_day", "year_whole", "other_order"):
        assert f"tables/mart_dev/{name}_team_x.py" in waiting
    assert "run project.check(query)" in waiting


# --- What each line says to run --------------------------------------------------------------


@pytest.mark.parametrize("name", FAULTS)
def test_the_lines_done_as_printed_give_the_scripts_rows(
        messy: Path, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    dev, original = older._dev(name), f"team_x.{name}"
    both = _after_two_nights(messy, name)
    assert _rows(both.ours, dev) != _rows(both.script_ran, original)
    printed = older._run_the_call(_lines(messy, both.ours)[name], both.ours)
    if "waits on you" in printed:  # The queries kept whole as Hive ask you to read them.
        assert "REVIEWED" in printed
        if name in OTHER_COLUMNS:
            assert "Don't drop it yet: REVIEWED in that file still waits on you" in printed
        Project(messy).write_decision(dev, "REVIEWED", True)

    line = _lines(messy, both.ours)[name]
    assert older.MADE_AGAIN in line
    code = older._code_of_the_rows(line)
    assert ("drop_table=True" in code) == (name in OTHER_COLUMNS)
    _run_the_code(messy, line, both.ours, monkeypatch)

    assert _rows(both.ours, dev) == _rows(both.script_ran, original)
    assert name not in _lines(messy, both.ours)
    # The next night of each, a new session.
    both.tables = {dev: Project(messy).table(dev)}
    both.run_once({}, "")
    assert _rows(both.ours, dev) == _rows(both.script_ran, original)


@pytest.mark.parametrize("name", ["keyed_day", "other_order_day", "cents"])
def test_a_prod_copys_lines_done_as_printed_give_the_scripts_rows(
        messy: Path, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    dev, prod, original = older._dev(name), f"mart.{name}_team_x", f"team_x.{name}"
    both = _after_two_nights(messy, name)
    with contextlib.redirect_stdout(io.StringIO()):
        Project(messy).table(prod).create(both.ours.execute)
        Project(messy).table(prod).write(both.ours.execute)
    lines = _lines(messy, both.ours)
    assert "It is the prod copy of" in lines[f"{name} in prod"]
    older._run_the_call(lines[name], both.ours)
    with contextlib.redirect_stdout(io.StringIO()):
        Project(messy).table(dev).promote()

    line = _lines(messy, both.ours)[f"{name} in prod"]
    assert f'project.table("{prod}")' in line
    _run_the_code(messy, line, both.ours, monkeypatch)
    assert _rows(both.ours, prod) == _rows(both.script_ran, original)
    assert f"{name} in prod" not in _lines(messy, both.ours)


@pytest.mark.parametrize("name", ["other_order", "other_order_day"])
def test_a_write_into_the_old_columns_settles_nothing(messy: Path, name: str) -> None:
    """By the log alone, with no query: the table still has its old columns, so what a night's
    write saves is as wrong as before."""
    dev = older._dev(name)
    both = _after_two_nights(messy, name)
    older._run_the_call(_lines(messy, both.ours)[name], both.ours)
    line = older._rows_line(messy, dev)
    assert "stays until admin/log.csv holds its drop, then" in line
    assert re.search(r"in the order region(,| and) label.*and the file's label(,| and) region",
                     line)
    Project(messy).table(dev).write(both.ours.execute)
    assert older._rows_line(messy, dev) == line


def test_nothing_is_dropped_where_what_comes_after_would_stop(
        messy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The file edited since the line was printed, or a column the original no longer has."""
    held = {}
    for name in ("cents", "cents_day"):
        both = _after_two_nights(messy, name)
        older._run_the_call(_lines(messy, both.ours)[name], both.ours)
        held[name] = both.ours, _lines(messy, both.ours)[name]
    for name, (hive, line) in held.items():
        dev = older._dev(name)
        before = _rows(hive, dev)
        if name == "cents":
            path = messy / older._file_of(dev)
            path.write_text(path.read_text(encoding="utf-8").replace(
                "INSERT_OVERWRITE(cents_team_x)", "INSERT_OVERWRITE(cents_team_x, nights=2)"),
                encoding="utf-8")
        else:
            renamed = hive.tables[f"team_x.{name}"]
            renamed.data = {"region": "string", "net": "double"}
        with pytest.raises(Exception, match=r"nights|no such column"):
            _run_the_code(messy, line, hive, monkeypatch)
        assert _rows(hive, dev) == before


def test_the_calls_for_a_day_with_no_rows_give_the_scripts_rows(
        messy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    name, dev = "two_days", older._dev("two_days")
    both = _after_two_nights(messy, name)
    held = both.script_ran.tables[f"team_x.{name}"]
    held.rows.append((1, 9000, "2026-09-23"))
    both.ours.tables[dev].rows = list(held.rows)
    line = _lines(messy, both.ours)[name]
    code = ["from warehouse import execute",
            *[each.removeprefix("    ") for each in line.splitlines() if each.startswith("  ")],
            f'project.table("{dev}").write(execute)']
    older._run_in_the_workbench(messy, "\n".join(code), both.ours, monkeypatch)
    both.script_ran.execute(_script(name))
    assert _rows(both.ours, dev) == _rows(both.script_ran, f"team_x.{name}")
    path = messy / older._file_of(dev)
    path.write_text(f"{path.read_text(encoding='utf-8')}\n{older.SETTLED}\n", encoding="utf-8")
    assert name not in _lines(messy, both.ours)


# --- A table beside its own file --------------------------------------------------------------


def test_a_right_file_whose_table_has_other_columns_is_named(
        messy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    name, dev = "right_money", older._dev("right_money")
    both = _after_two_nights(messy, name)
    assert name not in _lines(messy, both.ours)
    created = "CREATE TABLE {} (amount INT, region STRING, runs BIGINT)"
    both.ours.execute(f"DROP TABLE {dev}")
    assert name not in _lines(messy, both.ours)  # Not created yet.
    both.ours.execute(created.format(dev))
    line = _lines(messy, both.ours)[name]
    assert "its columns are in the order amount, region and runs, and the file's region" in line
    assert "amount is int there and bigint in the file" in line
    _run_the_code(messy, line, both.ours, monkeypatch)
    assert _rows(both.ours, dev)[0] == ["region", "amount", "runs"]
    assert name not in _lines(messy, both.ours)
    both.ours.execute(f"DROP TABLE {dev}")
    both.ours.execute(created.format(dev))
    path = messy / older._file_of(dev)
    path.write_text(f"{path.read_text(encoding='utf-8')}\n{older.SETTLED}\n", encoding="utf-8")
    assert name not in _lines(messy, both.ours)


def test_convert_says_when_the_file_before_gave_other_columns(messy: Path) -> None:
    """A table that is right, converted again from a script that has changed."""
    hive = _warehouse()
    assert "right_money" not in _lines(messy, hive)
    hive.execute("DROP TABLE team_x.right_money")
    hive.execute("CREATE TABLE team_x.right_money (region STRING, runs BIGINT)")
    script = ("INSERT OVERWRITE TABLE team_x.right_money SELECT o.region, COUNT(*) AS runs "
              "FROM sales.orders o GROUP BY o.region;")
    file = older._file_of(older._dev("right_money"))
    printed = {}
    for time in ("first", "again"):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            onboarding.convert("right_money", script, query=hive.query, overwrite={
                file: "overwrite", file.replace(".py", ".hql"): "overwrite",
                file.replace(".py", ".original.hql"): "overwrite"} if time == "again" else {
                file: "overwrite", file.replace(".py", ".original.hql"): "overwrite"})
        printed[time] = said.getvalue()
    assert "the file before gave it other columns" in printed["first"]
    assert "it has amount, which the file doesn't give" in printed["first"]
    assert "table.change(execute, drop_table=True)" in printed["first"]
    assert "the file before" not in printed["again"].partition("carried")[0]


# --- The same scripts, converted today --------------------------------------------------------


@pytest.mark.parametrize("name", [*CREATES, *MADE])
def test_each_script_converted_today_gives_its_rows_or_says_so(project: Path, name: str
                                                               ) -> None:
    case = _case(name)
    printed = convert(case)
    if "REVIEWED" in printed:
        Project(project).write_decision(older._dev(name), "REVIEWED", True)
    if name == "counted":  # Its line says where the rows differ, with nothing to run.
        assert "it gives 0 where the SUM gave NULL" in printed
        return
    assert silent_differences(project, case, printed)[0] == []


@pytest.mark.parametrize(("name", "kinds"), [
    ("stacked_types", {"share": "double"}), ("year_whole", {"y": "int"}),
    ("cents", {"gross": None, "most": None})])
def test_a_type_is_hives_or_asked_for(project: Path, name: str,
                                      kinds: dict[str, str | None]) -> None:
    """With nothing to DESCRIBE, as for a table the script makes itself."""
    convert(_case(name), described=False)
    code = code_of(project, f"team_x.{name}")
    for column, kind in kinds.items():
        if kind is None:
            assert re.search(rf'"{column}": COLUMN_\d+_TYPE or "string"', code), code
        else:
            assert f'"{column}": "{kind}"' in code


def test_an_unchecked_write_of_several_days_sends_what_strict_mode_needs(project: Path) -> None:
    """Hive refuses PARTITION(dt) with no value in its default strict mode, where the script,
    which fixes each day, runs."""
    convert(_case("shared_from"))
    Project(project).write_decision(older._dev("shared_from"), "REVIEWED", True)
    sent: list[str] = []
    Project(project).table(older._dev("shared_from")).write(sent.append)
    assert sent[:2] == ["SET hive.exec.dynamic.partition=true",
                        "SET hive.exec.dynamic.partition.mode=nonstrict"]
    assert "PARTITION(dt)" in sent[2]
