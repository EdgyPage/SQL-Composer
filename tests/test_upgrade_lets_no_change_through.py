"""The Upgrade to 9 lets no table and no Scheduled run change without a word.

Toolbox 9's ticket 89: seven faults a review found in what the Upgrade's proof lets through and
in what its words say. A changed value must stop the Upgrade or be named in a box, a refusal
must name files the user can open, and the step it prints must work as it is printed, so the
tests here do each step as printed and upgrade again. The Project is the small one
test_upgrade_keeps_each_tables_hive.py makes.
"""

from __future__ import annotations

import re
import shutil
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import test_upgrade_keeps_each_tables_hive as keeping
import test_upgrades as upgrading
from conftest import project_on_the_path, toolbox_module
from test_upgrade_keeps_each_tables_hive import (
    DAYS, FIRST_DAY, JOB_DAY, JOB_DAY_FILE, JOB_DAY_REFERENCE, ON_THE_PATH, PROJECT_MODULES,
    TEAM_DAY, TEAM_DAY_FILE, WAREHOUSE, add_cell, add_to_file, change_cell, checklist,
    file_text, given_by, refused, upgrade, write_database, write_file, write_reference,
    write_table_notebook,
)
from test_upgrade_stops_only_for_what_is_needed import boxes_naming, write_source

from sqlglot_composer import project

notebooks = toolbox_module("notebooks")
upgrade_tables = toolbox_module("upgrade_tables")

small = keeping.small
TEAM_DAY_REFERENCE = "references/mart__team_day.py"
DAILY = "scheduled_runs/daily/daily.ipynb"
THE_TOOLBOXS_STAR = "from sqlglot_composer import *\n"
YOUR_DAYS = "from building_blocks.dates import days_between\n"
AS_IT_WAS = "The Project is as it was before this call."
# Your days_between leaves the last day out, and 9's own holds it.
TWO_DAYS = 'days_between("2026-09-22", "2026-09-24")'


def write_run(root: Path, relative: str, *cells: str) -> Path:
    """A Scheduled run's notebook, its first cell finding the Project as 8.10's did."""
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    first, *rest = cells
    notebooks.write_notebook(path, [("code", ON_THE_PATH + first),
                                    *(("code", cell) for cell in rest)])
    return path


def names_after(run: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """Each name a Scheduled run holds once its cells have run, from its own folder."""
    beside_it = tuple(path.stem for path in run.parent.glob("*.py"))
    with project_on_the_path(run.parent, beside_it):
        return upgrading._run_cells_in_order(run, monkeypatch)


# --- A name of Python's own -------------------------------------------------------------------


NEWEST_FIRST = '''def sorted(days):
    """Newest first."""
    return list(reversed(days))
'''


def test_a_trial_function_named_as_one_of_pythons_never_reaches_the_table(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_cell(small, JOB_DAY, NEWEST_FIRST)
    change_cell(small, JOB_DAY, FIRST_DAY,
                'FIRST_DAY = sorted(["2026-09-20", "2026-09-21"])[0]\n')
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_a_trial_value_named_as_a_function_of_pythons_never_reaches_another_function(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # totals() is a function of the user's own, which an Upgrade never calls.
    add_cell(small, TEAM_DAY, "min = 5")
    change_cell(small, TEAM_DAY, "at_least(team_day.dt, FIRST_DAY)",
                'at_least(team_day.dt, min("2026-09-22", "2026-09-23"))')
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-22'" in given_by(small, "mart.team_day", "totals")


def test_a_trial_value_named_as_a_function_the_logic_calls_on_import_stops_nothing(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_cell(small, JOB_DAY, "max = 10")
    change_cell(small, JOB_DAY, FIRST_DAY, 'FIRST_DAY = max("2026-09-19", "2026-09-20")\n')
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


FIRST_OF = '''def first_of(days):
    return sorted(days)[0]
'''


def call_a_helper(root: Path) -> None:
    """Have mart.job_day's rows() call first_of(), which only a cell above the logic makes."""
    change_cell(root, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                'at_least(job_events.dt, first_of(["2026-09-20", "2026-09-21"]))')


def test_a_helper_brings_no_function_of_pythons_own_name_with_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_cell(small, JOB_DAY, f"{NEWEST_FIRST}\n\n{FIRST_OF}")
    call_a_helper(small)
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_a_write_that_worked_only_beside_another_cell_is_said_not_to_be_compared(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 8.x's project.load ran the logic cell alone, so it stopped at first_of there.
    add_cell(small, JOB_DAY, FIRST_OF)
    call_a_helper(small)
    said = " ".join(upgrade(small, monkeypatch).split())
    assert "mart.job_day's write() wasn't compared" in said
    assert "NameError: name 'first_of' is not defined" in said
    assert "1 table gives the same Hive" in checklist(small)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_a_run_gets_no_box_for_a_table_whose_logic_lacked_only_another_cells_helper(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 8.10's project.load stopped at first_of as it ran the logic. The new file holds it.
    add_cell(small, JOB_DAY, FIRST_OF)
    change_cell(small, JOB_DAY, FIRST_DAY,
                'FIRST_DAY = first_of(["2026-09-20", "2026-09-21"])\n')
    run = write_run(small, DAILY, "from references.mart__job_day import job_day")
    said = " ".join(upgrade(small, monkeypatch).split())
    assert "mart.job_day wasn't compared with what it gave before" in said
    assert boxes_naming(small, DAILY) == []
    assert names_after(run, monkeypatch)["job_day"]._name == "mart.job_day"
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")


def test_a_wrong_helper_the_upgrade_copies_in_stops_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    change_cell(small, JOB_DAY, FIRST_DAY,
                'FIRST_DAY = sorted(["2026-09-20", "2026-09-21"])[0]\n')
    read_logic = upgrade_tables.notebook_logic

    def with_a_wrong_helper(notebook: Path, root: Path) -> str:
        logic = read_logic(notebook, root)
        return f"{NEWEST_FIRST}\n\n{logic}" if notebook.stem == "mart__job_day" else logic

    monkeypatch.setattr(upgrade_tables, "notebook_logic", with_a_wrong_helper)
    said = refused(small, monkeypatch)
    assert "mart.job_day's write() gave" in said
    assert "dt >= '2026-09-20'" in said
    assert "dt >= '2026-09-21'" in said


def test_a_value_named_as_one_of_pythons_in_a_reference_stops_the_upgrade(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Only totals() reads min, which an Upgrade never calls. In 8.10 the logic never saw the
    # reference's: in one file with it, it does.
    add_to_file(small, TEAM_DAY_REFERENCE, "\nmin = 5\n")
    change_cell(small, TEAM_DAY, "at_least(team_day.dt, FIRST_DAY)",
                'at_least(team_day.dt, min("2026-09-22", "2026-09-23"))')
    said = refused(small, monkeypatch)
    assert "in mart.team_day, min was `min of builtins`" in said
    assert "is now `5`" in said
    assert "Give your own min another name wherever it is used" in said
    # The step it gives works.
    write_file(small, TEAM_DAY_REFERENCE, file_text(small, TEAM_DAY_REFERENCE).replace(
        "\nmin = 5\n", "\nleast = 5\n"))
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-22'" in given_by(small, "mart.team_day", "totals")


# --- A name of yours that 9's star import gives, reached through another file -----------------


def star_import_a_helper_beside_the_run(root: Path) -> str:
    write_file(root, "scheduled_runs/daily/helper.py", DAYS)
    return f"from helper import *\n{THE_TOOLBOXS_STAR}"


def star_import_a_helper_beside_a_folder_of_its_name(root: Path) -> str:
    # Python reads helper.py, as the folder has no __init__.py.
    write_file(root, "scheduled_runs/daily/helper/notes.txt", "What helper.py holds.\n")
    return star_import_a_helper_beside_the_run(root)


def star_import_a_block_that_star_imports_the_toolbox(root: Path) -> str:
    write_file(root, "building_blocks/dates.py", DAYS)
    write_file(root, "building_blocks/common.py", THE_TOOLBOXS_STAR)
    return f"{YOUR_DAYS}from building_blocks.common import *\n"


def star_import_a_block_that_does_so_through_another(root: Path) -> str:
    write_file(root, "building_blocks/toolbox.py", THE_TOOLBOXS_STAR)
    lines = star_import_a_block_that_star_imports_the_toolbox(root)
    write_file(root, "building_blocks/common.py", "from .toolbox import *\n")
    return lines


def star_import_a_setup_file_beside_the_run(root: Path) -> str:
    write_file(root, "building_blocks/dates.py", DAYS)
    write_file(root, "scheduled_runs/daily/run_setup.py", THE_TOOLBOXS_STAR)
    return f"{YOUR_DAYS}from run_setup import *\n"


@pytest.mark.parametrize("write_imports", [
    star_import_a_helper_beside_the_run, star_import_a_helper_beside_a_folder_of_its_name,
    star_import_a_block_that_star_imports_the_toolbox,
    star_import_a_block_that_does_so_through_another, star_import_a_setup_file_beside_the_run,
], ids=lambda write: write.__name__)
def test_a_scheduled_run_keeps_your_function_where_a_star_comes_through_another_file(
        small: Path, monkeypatch: pytest.MonkeyPatch,
        write_imports: Callable[[Path], str]) -> None:
    run = write_run(small, DAILY, write_imports(small), f"days = {TWO_DAYS}")
    upgrade(small, monkeypatch)
    assert names_after(run, monkeypatch)["days"] == ["2026-09-22", "2026-09-23"]


def test_a_run_reads_the_projects_own_file_before_one_beside_it(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 8.x's Setup cell puts the Project's folder first on the path, so its helper.py is read.
    write_file(small, "helper.py", DAYS)
    write_file(small, "scheduled_runs/daily/helper.py", "LEAST = 1\n")
    run = write_run(small, DAILY, f"from helper import *\n{THE_TOOLBOXS_STAR}",
                    f"days = {TWO_DAYS}")
    upgrade(small, monkeypatch)
    assert names_after(run, monkeypatch)["days"] == ["2026-09-22", "2026-09-23"]


def read_your_days_beside_a_star_through_a_block(root: Path, where: str) -> None:
    """Have mart.job_day's write() read your days_between, in its logic or in a Building block
    it calls, where the Toolbox's star import comes through another block."""
    lines = star_import_a_block_that_star_imports_the_toolbox(root)
    if where == "the logic":
        change_cell(root, JOB_DAY, THE_TOOLBOXS_STAR, lines)
        condition = f"is_in(job_events.dt, {TWO_DAYS})"
    else:
        write_file(root, "building_blocks/recent.py", f"{lines}\n\ndef recent(column):\n"
                   f"    return is_in(column, {TWO_DAYS})\n")
        change_cell(root, JOB_DAY, FIRST_DAY, "from building_blocks.recent import recent\n")
        condition = "recent(job_events.dt)"
    change_cell(root, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)", condition)


@pytest.mark.parametrize("where", ["the logic", "a Building block"])
def test_a_table_keeps_your_function_where_the_toolboxs_star_comes_through_a_block(
        small: Path, monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    read_your_days_beside_a_star_through_a_block(small, where)
    upgrade(small, monkeypatch)
    hive = given_by(small, "mart.job_day")
    assert "'2026-09-23'" in hive
    assert "'2026-09-24'" not in hive


@pytest.mark.parametrize("where", ["the logic", "a Building block"])
def test_a_star_import_the_upgrade_leaves_over_your_function_stops_it(
        small: Path, monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    read_your_days_beside_a_star_through_a_block(small, where)
    # A fault of the Upgrade's own: it adds no import of yours under the star import.
    monkeypatch.setattr(upgrade_tables, "with_your_names_kept",
                        lambda texts, module, root, beside=None: texts)
    said = refused(small, monkeypatch)
    assert "mart.job_day's write() gave" in said
    before, now = said.split("and now gives", 1)
    assert "'2026-09-24'" not in before
    assert "'2026-09-24'" in now


def test_a_run_that_may_read_your_function_from_a_library_gets_a_box_naming_its_star_import(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 8.10's star gave no days_between, so it came from the library, which nothing here reads.
    stars = f"from team_library import *\n{THE_TOOLBOXS_STAR}"
    write_run(small, DAILY, stars, f"days = {TWO_DAYS}")
    write_run(small, "scheduled_runs/weekly/weekly.ipynb", stars, "days = [today()]")
    upgrade(small, monkeypatch)
    [box] = boxes_naming(small, "from team_library import *")
    assert DAILY in box
    assert "days_between" in box


def test_a_library_star_imported_by_a_block_the_run_reads_is_named_with_its_file(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "building_blocks/common.py",
               f"from team_library import *\n{THE_TOOLBOXS_STAR}")
    write_run(small, DAILY, "from building_blocks.common import *", f"days = {TWO_DAYS}")
    upgrade(small, monkeypatch)
    [box] = boxes_naming(small, "days_between")
    assert DAILY in box
    assert "`from team_library import *` in building_blocks/common.py" in box
    assert "`from team_library import days_between`" in box


# --- A table that reads one whose logic asks the warehouse as it is imported ------------------


# What the Project's own query gives: the Partitions of the table it is asked for.
ANSWERS = WAREHOUSE.replace(
    "_connection = None\n", "import pandas as pd\n\n_connection = None\n").replace(
    "    return _connection.query(hive)\n",
    '    return pd.DataFrame({"partition": ["dt=2026-09-23", "dt=2026-09-24"]})\n')
NEWEST = "NEWEST = latest_partition(job_events.dt, query)\n"


@pytest.fixture
def asking(small: Path) -> Path:
    """The small Project, whose mart.job_day asks the warehouse for a day as it is imported.
    mart.team_day reads only its Table reference."""
    write_file(small, "warehouse.py", ANSWERS)
    change_cell(small, JOB_DAY, FIRST_DAY, f"from warehouse import query\n{NEWEST}")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "at_least(job_events.dt, NEWEST)")
    return small


def test_a_table_that_reads_one_whose_logic_asks_the_warehouse_is_compared(
        asking: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    said = upgrade(asking, monkeypatch)
    assert "mart.job_day wasn't checked" in said
    assert "mart.team_day" not in said
    assert "1 table gives the same Hive" in checklist(asking)
    assert "dt >= '2026-09-20'" in given_by(asking, "mart.team_day")


def with_another_day_in_team_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """Have the Upgrade write mart.team_day's file with another FIRST_DAY, as a fault of its
    own."""
    write_table_text = upgrade_tables.table_text

    def faulty_text(reference: str, logic: str, name: str, *rest: object,
                    **named: object) -> str:
        text = write_table_text(reference, logic, name, *rest, **named)
        return text.replace("2026-09-20", "2026-09-21") if name == "mart.team_day" else text

    monkeypatch.setattr(upgrade_tables, "table_text", faulty_text)


def test_a_change_in_a_table_that_reads_one_whose_logic_asks_the_warehouse_stops_the_upgrade(
        asking: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with_another_day_in_team_day(monkeypatch)
    said = refused(asking, monkeypatch)
    assert "mart.team_day's write() gave" in said
    assert "dt >= '2026-09-20'" in said
    assert "dt >= '2026-09-21'" in said


def test_your_function_through_a_block_is_kept_beside_a_table_that_asks_the_warehouse(
        asking: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lines = star_import_a_block_that_star_imports_the_toolbox(asking)
    change_cell(asking, TEAM_DAY, THE_TOOLBOXS_STAR, lines)
    change_cell(asking, TEAM_DAY, "at_least(job_day.dt, FIRST_DAY)",
                'is_in(job_day.dt, days_between("2026-09-20", "2026-09-21"))')
    upgrade(asking, monkeypatch)
    hive = given_by(asking, "mart.team_day")
    assert "'2026-09-20'" in hive
    assert "'2026-09-21'" not in hive


def test_a_table_that_needs_the_logic_of_one_that_asks_the_warehouse_is_said_to_be_read_once(
        asking: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # With mart.job_day's columns alone in its place, write() stops at rows(), which is no
    # fault of the Upgrade's: 8.10's write() asked the warehouse too.
    change_cell(asking, TEAM_DAY, FIRST_DAY,
                f"{FIRST_DAY}from sqlglot_composer import project\n")
    change_cell(asking, TEAM_DAY, "statement(INSERT_OVERWRITE(team_day), *rows())",
                'statement(INSERT_OVERWRITE(team_day), *project.load("mart.job_day").rows())')
    said = [" ".join(line.split()) for line in upgrade(asking, monkeypatch).splitlines()]
    [line] = [line for line in said if "mart.team_day" in line]
    assert "warehouse" in line
    assert re.search(r"[Rr]ead its Hive (once|there)", line)
    assert any("mart.team_day" in box and "wasn't" in box
               for box in checklist(asking).splitlines() if box.startswith("- [ ] "))


# --- A value the proof can't read, and a reference's own value --------------------------------


@pytest.fixture
def libraries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A folder outside the Project that Python finds libraries in, as site-packages is."""
    folder = tmp_path / "libraries"
    folder.mkdir()
    monkeypatch.syspath_prepend(folder)
    yield folder
    for path in folder.glob("*.py"):
        sys.modules.pop(path.stem, None)


AN_INDEX, A_LIST = "pd.Index(['{}'])", "['{}']"


@pytest.mark.parametrize("in_the_library, in_the_reference", [
    (A_LIST, AN_INDEX), (AN_INDEX, A_LIST)], ids=["now without a text", "now with one"])
def test_a_value_that_can_be_compared_on_one_side_alone_stops_the_upgrade(
        small: Path, libraries: Path, monkeypatch: pytest.MonkeyPatch, in_the_library: str,
        in_the_reference: str) -> None:
    # Only totals() reads DAYS, which an Upgrade never calls. In 8.10 it read the library's:
    # in one file with the reference, that import comes first.
    (libraries / "team_days.py").write_text(
        f"import pandas as pd\n\nDAYS = {in_the_library.format('2026-09-24')}\n",
        encoding="utf-8")
    given_twice = f"\nimport pandas as pd\n\nDAYS = {in_the_reference.format('2026-01-01')}\n"
    add_to_file(small, TEAM_DAY_REFERENCE, given_twice)
    change_cell(small, TEAM_DAY, THE_TOOLBOXS_STAR,
                f"{THE_TOOLBOXS_STAR}from team_days import *\n")
    change_cell(small, TEAM_DAY, "at_least(team_day.dt, FIRST_DAY)",
                "is_in(team_day.dt, DAYS)")
    said = refused(small, monkeypatch)
    assert "in mart.team_day, DAYS " in said
    assert "a value the Upgrade can't compare" in said
    assert "Leave only the last" in said
    # The step it gives works.
    write_file(small, TEAM_DAY_REFERENCE,
               file_text(small, TEAM_DAY_REFERENCE).replace(given_twice, ""))
    upgrade(small, monkeypatch)
    assert "'2026-09-24'" in given_by(small, "mart.team_day", "totals")


def import_it_in_a_run(root: Path) -> Path:
    return write_run(root, DAILY, "from references.mart__job_day import LEAST")


def import_it_in_a_file_beside_a_run(root: Path) -> Path:
    write_file(root, "scheduled_runs/daily/helper.py",
               "from references.mart__job_day import LEAST\n")
    return write_run(root, DAILY, "from helper import LEAST")


def import_it_in_a_block_a_run_reads(root: Path) -> Path:
    write_file(root, "building_blocks/limits.py", "from references.mart__job_day import LEAST\n"
               "\n\ndef limit():\n    return LEAST\n")
    return write_run(root, DAILY, "from building_blocks.limits import limit\nLEAST = limit()")


@pytest.mark.parametrize("import_it", [
    import_it_in_a_run, import_it_in_a_file_beside_a_run, import_it_in_a_block_a_run_reads,
], ids=lambda write: write.__name__)
def test_a_references_value_the_logic_changes_stops_the_upgrade_only_where_a_file_imports_it(
        small: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        import_it: Callable[[Path], Path]) -> None:
    # In 8.10 the reference's LEAST stayed 1, whatever the logic did with its own.
    add_to_file(small, JOB_DAY_REFERENCE, "\nLEAST = 1\n")
    change_cell(small, JOB_DAY, "import job_day\n", "import LEAST, job_day\n")
    change_cell(small, JOB_DAY, FIRST_DAY, f"{FIRST_DAY}LEAST += 6\n")
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "at_least(job_events.dt, FIRST_DAY), at_least(job_events.minutes, LEAST)")
    alone = shutil.copytree(small, tmp_path / "alone")
    upgrade(alone, monkeypatch)
    assert "2 tables give the same Hive" in checklist(alone)
    run = import_it(small)
    said = refused(small, monkeypatch)
    assert "mart.job_day" in said
    assert "Rename LEAST" in said
    assert JOB_DAY in said
    # The step it gives works.
    change_cell(small, JOB_DAY, "import LEAST, ", "import LEAST as SHORTEST, ")
    change_cell(small, JOB_DAY, "LEAST += 6\n", "SHORTEST += 6\n")
    change_cell(small, JOB_DAY, "job_events.minutes, LEAST)", "job_events.minutes, SHORTEST)")
    upgrade(small, monkeypatch)
    assert "job_events.minutes >= 7" in given_by(small, "mart.job_day")
    assert names_after(run, monkeypatch)["LEAST"] == 1


def test_the_step_for_a_references_list_the_logic_adds_to_changes_a_copy(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_to_file(small, JOB_DAY_REFERENCE, '\nKEPT = ["2026-09-22"]\n')
    change_cell(small, JOB_DAY, "import job_day\n", "import KEPT, job_day\n")
    change_cell(small, JOB_DAY, FIRST_DAY, 'KEPT.append("2026-09-23")\n')
    change_cell(small, JOB_DAY, "at_least(job_events.dt, FIRST_DAY)",
                "is_in(job_events.dt, KEPT)")
    run = write_run(small, DAILY, "from references.mart__job_day import KEPT")
    said = refused(small, monkeypatch)
    [(name, copied)] = re.findall(r"write `import KEPT as (\w+)`, and below it `([^`]+)`", said)
    # The step it gives works.
    change_cell(small, JOB_DAY, "import KEPT, ", f"import KEPT as {name}, ")
    change_cell(small, JOB_DAY, "KEPT.append(", f"{copied}\n{name}.append(")
    change_cell(small, JOB_DAY, "is_in(job_events.dt, KEPT)", f"is_in(job_events.dt, {name})")
    upgrade(small, monkeypatch)
    assert "('2026-09-22', '2026-09-23')" in given_by(small, "mart.job_day")
    assert names_after(run, monkeypatch)["KEPT"] == ["2026-09-22"]


# --- The steps a refusal prints ---------------------------------------------------------------


YEARLY = "tables/mart__2024_fails/mart__2024_fails.ipynb"
YEARLY_LOGIC = '''# logic
from sqlglot_composer import *
from references.mart__2024_fails import t_2024_fails
from references.ops__job_events import job_events


def write():
    return statement(
        INSERT_OVERWRITE(t_2024_fails),
        SELECT(job_events.job_id, AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(between(job_events.dt, "2024-01-01", "2024-12-31")),
        GROUP_BY(job_events.job_id, job_events.dt),
    )
'''


def write_the_yearly_table_and_its_reader(root: Path) -> None:
    """mart.2024_fails, which 8.10 wrote and listed in admin/registry.csv, and mart.team_day,
    which reads it by an import and by project.load."""
    reference = "references/mart__2024_fails.py"
    write_reference(root, "mart.2024_fails", "job and day", {
        "job_id": "bigint", "minutes": "bigint", "dt": "string"}, ["job_id", "dt"])
    write_file(root, reference, file_text(root, reference).replace(
        "\n2024_fails = Table(", "\nt_2024_fails = Table("))
    write_table_notebook(root, YEARLY, YEARLY_LOGIC)
    add_to_file(root, "admin/registry.csv", "".join(
        f"{kind},mart.2024_fails,2026-09-25 06:00:00,\n"
        for kind in ("reference", "table_folder")))
    change_cell(root, TEAM_DAY, FIRST_DAY,
                f"{FIRST_DAY}from sqlglot_composer import project\n"
                "from references.mart__2024_fails import t_2024_fails\n")
    change_cell(root, TEAM_DAY, "def totals():",
                'def yearly():\n    return project.load("mart.2024_fails").write()\n\n\n'
                "def fails():\n    return statement(SELECT(t_2024_fails.job_id), "
                "FROM(t_2024_fails, reads_all_partitions=True))\n\n\ndef totals():")


def rename_the_yearly_table_as_printed(root: Path, said: str) -> None:
    """Do the step for a table whose name Python can't import: each part only where the
    refusal prints it."""
    old, new = "2024_fails", "t_2024_fails"
    reference = "references/mart__2024_fails.py"
    assert f"RENAME TO mart.{new}" in said
    assert f"write that name in {reference} and in the table's notebook" in said
    assert f"name both files and the Table folder mart__{new}" in said
    for relative in (reference, YEARLY):
        text = file_text(root, relative).replace(f"mart.{old}", f"mart.{new}")
        write_file(root, relative, text.replace(f"mart__{old}", f"mart__{new}"))
    (root / reference).rename(root / f"references/mart__{new}.py")
    (root / YEARLY).rename((root / YEARLY).with_name(f"mart__{new}.ipynb"))
    (root / YEARLY).parent.rename(root / f"tables/mart__{new}")
    if f"from references.mart__{new} import {new}" in said:
        change_cell(root, TEAM_DAY, f"mart__{old}", f"mart__{new}")
    if 'project.load("' in said:
        change_cell(root, TEAM_DAY, f'load("mart.{old}")', f'load("mart.{new}")')
    if "admin/registry.csv" in said:
        registry = file_text(root, "admin/registry.csv")
        write_file(root, "admin/registry.csv", registry.replace(f"mart.{old}", f"mart.{new}"))


def test_the_step_for_a_name_python_cannot_import_leaves_both_tables_their_write(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_the_yearly_table_and_its_reader(small)
    rename_the_yearly_table_as_printed(small, refused(small, monkeypatch))
    upgrade(small, monkeypatch)
    for file in (TEAM_DAY_FILE, "tables/mart/t_2024_fails.py"):
        assert "\ndef write():" in file_text(small, file)
        assert "WRITTEN_BY_RUNS = False" not in file_text(small, file)
    assert "FROM mart.job_day AS job_day" in given_by(small, "mart.team_day")
    for name, function in (("mart.t_2024_fails", "write"), ("mart.team_day", "yearly")):
        hive = given_by(small, name, function)
        assert "INSERT OVERWRITE TABLE mart.t_2024_fails" in hive
        assert "BETWEEN '2024-01-01' AND '2024-12-31'" in hive


# --- What a refusal and a mark say of a table's code ------------------------------------------


OWN_DAYS = '''def days_between(first, last):
    return [first]


'''


def make_days_between_above_the_star(root: Path) -> None:
    change_cell(root, TEAM_DAY, THE_TOOLBOXS_STAR, f"{OWN_DAYS}{THE_TOOLBOXS_STAR}")
    change_cell(root, TEAM_DAY, "at_least(job_day.dt, FIRST_DAY)",
                f"is_in(job_day.dt, {TWO_DAYS})")


def rename_days_between(root: Path) -> None:
    change_cell(root, TEAM_DAY, "def days_between(", "def my_days(")
    change_cell(root, TEAM_DAY, TWO_DAYS, TWO_DAYS.replace("days_between", "my_days"))


def use_a_database_whole(root: Path) -> None:
    write_database(root, "mart", ["job_day", "team_day"])
    change_cell(root, TEAM_DAY, "from references.mart__job_day import job_day\n",
                'from references import mart\n\njob_day = getattr(mart, "job_day")\n')
    change_cell(root, TEAM_DAY, "at_least(job_day.dt, FIRST_DAY)",
                'equals(job_day.dt, "2026-09-22")')


def name_the_table_after_a_dot(root: Path) -> None:
    change_cell(root, TEAM_DAY, '\njob_day = getattr(mart, "job_day")\n', "")
    cells = notebooks.read_cells(root / TEAM_DAY)
    number = [text.startswith("# logic") for _, text in cells].index(True) + 1
    text = re.sub(r"(?<![\w.])job_day\b", "mart.job_day", cells[number - 1][1])
    notebooks.write_cell_text(root / TEAM_DAY, number, text)


@pytest.mark.parametrize("make_it, line, do_the_step", [
    (make_days_between_above_the_star, "def days_between(first, last):", rename_days_between),
    (use_a_database_whole, 'job_day = getattr(mart, "job_day")', name_the_table_after_a_dot),
], ids=["your own name above the star", "a Database without a table name"])
def test_a_refusal_of_a_tables_code_names_its_two_files_and_quotes_the_line(
        small: Path, monkeypatch: pytest.MonkeyPatch, make_it: Callable[[Path], None],
        line: str, do_the_step: Callable[[Path], None]) -> None:
    make_it(small)
    said = refused(small, monkeypatch)
    assert TEAM_DAY_REFERENCE in said
    assert TEAM_DAY in said
    assert "# logic" in said
    assert f"`{line}`" in said
    # A line of the text the Upgrade put together is no line of a file the user has.
    assert not re.search(r"\bLine \d", said)
    # The step it gives works.
    do_the_step(small)
    upgrade(small, monkeypatch)
    hive = given_by(small, "mart.team_day")
    assert "'2026-09-22'" in hive
    assert "'2026-09-23'" not in hive


def test_a_refusal_for_one_file_says_the_project_is_as_it_was(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old = write_source(small, "raw.global", "t_global")
    change_cell(small, JOB_DAY, "from references.ops__job_events import job_events\n",
                "from references.raw__global import t_global as job_events\n")
    said = refused(small, monkeypatch)
    assert AS_IT_WAS in said
    # The step it gives works.
    [new] = re.findall(rf"rename {old} to (references/\w+\.py)", said)
    [view] = re.findall(r'write t_global = Table\("([\w.]+)", \.\.\.\) in it', said)
    write_file(small, old, file_text(small, old).replace("raw.global", view))
    (small / old).rename(small / new)
    change_cell(small, JOB_DAY, "references.raw__global", f"references.{Path(new).stem}")
    upgrade(small, monkeypatch)
    assert f"FROM {view} AS t_global" in given_by(small, "mart.job_day")


def check_loop_names_old_files(said: str, step: str, *files: str) -> None:
    """A refused loop names these files, each as it is once the Upgrade put the files back,
    and its fix is the move."""
    assert "The imports form a loop" in said
    assert step in said.split("Usual fix:")[1]
    for file in files:
        assert file in said
    assert "tables.mart" not in said
    assert "tables/mart/" not in said
    assert "Check the named file" not in said


def test_a_loop_of_two_tables_names_their_old_files_and_its_step_works(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # In 8.10 each read the other's Table reference alone, which is no loop.
    in_job_day = "from references.mart__team_day import team_day\n"
    change_cell(small, JOB_DAY, FIRST_DAY, f"{FIRST_DAY}{in_job_day}")
    change_cell(small, JOB_DAY, "def preview():",
                "def days_kept():\n    return statement(SELECT(team_day.dt), "
                "FROM(team_day, reads_all_partitions=True))\n\n\ndef preview():")
    said = refused(small, monkeypatch)
    check_loop_names_old_files(said, "inside the function that uses it", JOB_DAY, TEAM_DAY)
    # The step it gives works.
    change_cell(small, JOB_DAY, in_job_day, "")
    change_cell(small, JOB_DAY, "def days_kept():\n", f"def days_kept():\n    {in_job_day}")
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")
    assert "FROM mart.team_day" in given_by(small, "mart.job_day", "days_kept")


def test_a_loop_through_a_building_block_names_the_old_files_and_its_step_works(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    in_the_block = "from references.mart__job_day import job_day\n"
    write_file(small, "building_blocks/common.py", f"{in_the_block}\n{FIRST_DAY}")
    change_cell(small, JOB_DAY, FIRST_DAY, "from building_blocks.common import FIRST_DAY\n")
    change_cell(small, TEAM_DAY, in_the_block, "from building_blocks.common import job_day\n")
    said = refused(small, monkeypatch)
    check_loop_names_old_files(said, "in the # logic cell of each table that reads it", JOB_DAY,
                               "building_blocks/common.py")
    # The step it gives works.
    write_file(small, "building_blocks/common.py", FIRST_DAY)
    change_cell(small, TEAM_DAY, "from building_blocks.common import job_day\n", in_the_block)
    upgrade(small, monkeypatch)
    assert "dt >= '2026-09-20'" in given_by(small, "mart.job_day")
    assert "FROM mart.job_day AS job_day" in given_by(small, "mart.team_day")


def test_the_mark_on_a_write_that_reads_the_setup_cells_connection_works_as_it_says(
        small: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_file(small, "warehouse.py", ANSWERS)
    change_cell(small, JOB_DAY, "def write():\n    return statement(INSERT_OVERWRITE(job_day), "
                "*rows())", "def write():\n"
                "    newest = latest_partition(job_events.dt, conn.query)\n"
                "    return statement(INSERT_OVERWRITE(job_day), *rows()[:2],\n"
                "                     WHERE(equals(job_events.dt, newest)), rows()[-1])")
    upgrade(small, monkeypatch)
    text = file_text(small, JOB_DAY_FILE)
    lines = text.splitlines()
    mark = lines[lines.index("def write():") - 1]
    assert mark.startswith("# UPGRADE 9.0:")
    # The Toolbox calls write() with nothing.
    assert "Give this function" not in mark
    assert "`from warehouse import query`" in mark
    assert "in place of conn" in mark
    assert "Don't add an argument to create(), write() or preview()" in mark
    # What it says works.
    write_file(small, JOB_DAY_FILE, text.replace(f"{mark}\n", "").replace(
        "def write():\n", "def write():\n    from warehouse import query\n").replace(
            "conn.query", "query"))
    assert "dt = '2026-09-24'" in given_by(small, "mart.job_day")
    with project_on_the_path(small, PROJECT_MODULES):
        assert "UPGRADE" not in str(project.Project(small).check())
