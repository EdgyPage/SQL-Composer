"""The Project in 9 (toolbox-9-build ticket 06, B1 and B8): its tables and its Decision lines.

`Project.tables` walks `tables/<db>/`, each Database's folder, with no `registry.csv`;
`project.table("mart_dev.job_days")` gives the table its file holds; a Project action rewrites
only an `UPPER_CASE = ...` Decision line, found by `ast`, every other byte of the file kept;
and `admin/databases.py` gives the Dev and Prod Database settings as it does today. The tests
write a Project on disk, as a user's is, and read back what the user sees.
"""

from __future__ import annotations

import csv
import datetime
import importlib
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from conftest import add_byte_order_mark, project_on_the_path, tree_state

from sqlglot_composer import (
    database_settings, equals, lineage, notebooks, unchecked,
)
from sqlglot_composer.project import Project
from sqlglot_composer.project_databases import location_root

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer import equals
from sqlglot_composer.saved_tables import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
    descriptions={"minutes": "Whole minutes spent on the event"},
)
'''

JOB_DAYS_FILE = '''"""mart_dev.job_days - one row per job and day."""
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "dt": "string"},
    partitioned_by=["dt"],
    location="/data/your_team/mart_dev.db/job_days",
)

KIND = "rebuilt"
WRITE = None


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def preview() -> Statement:
    return statement(SELECT(job_events.job_id, job_events.dt),
                     FROM(job_events, reads_all_partitions=True))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_days), SELECT(job_events.job_id, job_events.dt),
                     FROM(job_events, reads_all_partitions=True))
'''

# A user's file as it is after they've worked in it: prose and a comment that read like the
# KIND line, a line of their own, odd spacing, a comment after the value, and a KIND inside a
# function of theirs. Only the module's own KIND line is the Decision line.
ODD_JOB_DAYS_FILE = '''"""mart_dev.job_days - Zoë's numbers. KIND = "history" is prose."""
# KIND = "history"  <- a note of mine, not the line
from sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, Statement, create_table, statement
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "dt": "string"},
    partitioned_by=["dt"],
)

MY_OWN   =  {"keep": "me"}   # a line of my own
KIND    =   "rebuilt"     # what it is, café-style
WRITE=None


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def _mine() -> str:
    KIND = "not this one"
    return KIND


def preview() -> Statement:
    return statement(SELECT(job_events.job_id, job_events.dt), FROM(job_events))


def write() -> Statement:
    return statement(INSERT_OVERWRITE(job_days), SELECT(job_events.job_id, job_events.dt),
                     FROM(job_events))
'''

DATABASES_FILE = '''"""databases - the settings of the two Databases you own."""

DEV = {"database": "mart_dev", "location_root": "/data/team/dev", "run_as": "svc_team_dev"}
PROD = {"database": "mart_prod", "location_root": "/data/team/prod", "run_as": "svc_team_prod"}
'''


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder, worked in and on Python's path, as a notebook in it has it; its
    `tables` package forgotten afterwards, so each test imports its own."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
        del sys.modules[name]


def _write(root: Path, relative: str, text: str, newline: str = "\n") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))
    importlib.invalidate_caches()
    return path


def _prod(text: str) -> str:
    return text.replace("mart_dev", "mart_prod")


def _forget_tables() -> None:
    for name in [each for each in sys.modules if each.split(".")[0] == "tables"]:
        del sys.modules[name]
    importlib.invalidate_caches()


# Project.tables and project.table


def test_tables_lists_every_table_by_its_database_folder(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "tables/mart_prod/job_days.py", _prod(JOB_DAYS_FILE))
    _write(root, "tables/mart_dev/job_days.hql", "INSERT OVERWRITE TABLE mart_dev.job_days\n")

    tables = Project(root).tables

    assert sorted(str(each) for each in tables) == [
        "mart_dev.job_days AS job_days",
        "mart_prod.job_days AS job_days",
        "ops.job_events AS job_events",
    ]


def test_tables_reads_the_folders_not_a_registry(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "admin/registry.csv", "kind,name\nsaved_table,mart_dev.gone\n")

    tables = Project(root).tables

    assert sorted(str(each) for each in tables) == [
        "mart_dev.job_days AS job_days", "ops.job_events AS job_events"]


def test_tables_writes_no_registry(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)

    Project(root).tables

    assert not list(root.rglob("registry.csv"))


def test_table_gives_the_table_its_file_holds(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "tables/mart_prod/job_days.py", _prod(JOB_DAYS_FILE))

    found = Project(root).table("mart_dev.job_days")

    from tables.mart_dev.job_days import job_days  # type: ignore[import-not-found]
    assert found is job_days


def test_table_gives_a_source_table(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)

    found = Project(root).table("ops.job_events")

    from tables.ops.job_events import job_events  # type: ignore[import-not-found]
    assert found is job_events


def test_table_refuses_a_table_with_no_file_naming_where_it_looked(root: Path) -> None:
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    with pytest.raises(ValueError, match="tables/mart_dev/team_days.py"):
        Project(root).table("mart_dev.team_days")


def _read_sheet(root: Path) -> list[dict[str, str]]:
    with open(root / "tables" / "reference_sheet.csv", encoding="utf-8", newline="") as rows:
        return list(csv.DictReader(rows))


def test_the_reference_sheet_lists_source_and_saved_columns_and_their_aliases(
        root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE +
           "duration = job_events.minutes\nfirst = equals(job_events.event_id, 1)\n")
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE + "day = job_days.dt\n")

    Project(root).refresh_reference_sheet()

    rows = _read_sheet(root)
    assert [(row["table"], row["column"], row["type"], row["aliases"]) for row in rows] == [
        ("mart_dev.job_days", "job_id", "bigint", ""),
        ("mart_dev.job_days", "dt", "string", "day"),
        ("ops.job_events", "event_id", "bigint", "first (a condition)"),
        ("ops.job_events", "job_id", "bigint", ""),
        ("ops.job_events", "minutes", "int", "duration"),
        ("ops.job_events", "dt", "string", ""),
    ]
    assert [row["column"] for row in rows if row["in_key"] == "yes"] == ["event_id"]
    assert [row["column"] for row in rows if row["partition"] == "yes"] == ["dt", "dt"]
    assert rows[4]["description"] == "Whole minutes spent on the event"
    assert all(row["exported_at"] for row in rows)


def test_refreshing_one_table_keeps_the_other_rows_and_leaves_out_unfinished_edits(
        root: Path) -> None:
    Project.start()
    project = Project(root)
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    project.refresh_reference_sheet()
    before = _read_sheet(root)

    _write(root, "tables/ops/job_events.py",
           JOB_EVENTS_FILE + "duration = job_events.minutes\n")
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE + "day = job_days.dt\n")
    project.refresh_reference_sheet("mart_dev.job_days")
    refreshed = _read_sheet(root)
    assert [row["aliases"] for row in refreshed if row["aliases"]] == ["day"]
    assert [row for row in refreshed if row["table"] == "ops.job_events"] == [
        row for row in before if row["table"] == "ops.job_events"]

    _write(root, "tables/mart_dev/job_days.py", "job_days = SavedTable(\n")
    report = project.refresh_reference_sheet("mart_dev.job_days")
    assert "tables/mart_dev/job_days.py" in repr(report)
    assert _read_sheet(root) == refreshed


def test_the_reference_sheet_waits_for_the_columns_line_then_reads_it(root: Path) -> None:
    Project.start()
    waiting = ("from sqlglot_composer import SavedTable\n"
               "COLUMNS = None  # Decision: Give each output a name and Hive type\n"
               'job_days = SavedTable("mart_dev.job_days", '
               'columns=COLUMNS or {"<fill in COLUMNS>": None})\n')
    _write(root, "tables/mart_dev/job_days.py", waiting)
    project = Project(root)
    assert "answer a COLUMNS line" in repr(project.refresh_reference_sheet())
    assert _read_sheet(root) == []

    project.write_decision("mart_dev.job_days", "COLUMNS", {"job_id": "bigint"})
    project.refresh_reference_sheet()

    assert [(row["column"], row["type"]) for row in _read_sheet(root)] == [
        ("job_id", "bigint")]


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_the_reference_sheet_reads_a_file_with_a_byte_order_mark_or_an_encoding_it_names(
        root: Path, encoding: str) -> None:
    Project.start()
    text = JOB_EVENTS_FILE.replace("Whole minutes", "Zoé's whole minutes")
    path = _write(root, "tables/ops/job_events.py", text)
    Project(root).refresh_reference_sheet()
    before = [{**row, "exported_at": ""} for row in _read_sheet(root)]
    assert "Zoé's whole minutes spent on the event" in [row["description"] for row in before]

    first_line = "# -*- coding: cp1252 -*-\n" if encoding == "cp1252" else ""
    path.write_bytes(f"{first_line}{text}".encode(encoding))
    Project(root).refresh_reference_sheet()

    assert [{**row, "exported_at": ""} for row in _read_sheet(root)] == before


def test_refreshing_a_list_keeps_each_report_and_all_the_tables(root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    report = Project(root).refresh_reference_sheet(["ops.job_events", "mart_dev.job_days"])
    assert report.lines[:2] == [
        "Wrote tables/reference_sheet.csv: 4 rows, 1 table.",
        "Wrote tables/reference_sheet.csv: 6 rows, 2 tables.",
    ]
    tables = {row["table"] for row in _read_sheet(root)}
    assert tables == {"ops.job_events", "mart_dev.job_days"}


def test_a_refresh_keeps_other_tables_by_column_name_after_the_sheet_is_reordered(
        root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    project = Project(root)
    project.refresh_reference_sheet()
    before = _read_sheet(root)
    sheet = root / "tables" / "reference_sheet.csv"
    with open(sheet, "w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, list(reversed(before[0])))
        writer.writeheader()
        writer.writerows(before)

    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE + "day = job_days.dt\n")
    project.refresh_reference_sheet("mart_dev.job_days")
    after = _read_sheet(root)
    assert [row["aliases"] for row in after if row["aliases"]] == ["day"]
    assert [row for row in after if row["table"] == "ops.job_events"] == [
        row for row in before if row["table"] == "ops.job_events"]


@pytest.mark.parametrize("header", [
    "table,column,type,partition,in_key,aliases,description",
    "table,column,type,partition,in_key,aliases,description,exported_at,column",
])
def test_a_partial_refresh_leaves_a_damaged_sheet_alone(root: Path, header: str) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    sheet = _write(root, "tables/reference_sheet.csv", header + "\n")
    with pytest.raises(ValueError, match="columns have changed"):
        Project(root).refresh_reference_sheet("ops.job_events")
    assert sheet.read_text(encoding="utf-8") == header + "\n"


@pytest.mark.parametrize("text", [
    JOB_EVENTS_FILE.replace("job_events = Table", "other = Table"),
    JOB_EVENTS_FILE.replace('"ops.job_events"', '"ops.other"'),
], ids=["assignment", "table-name"])
def test_the_sheet_explains_which_names_must_match_the_file(root: Path, text: str) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", text)
    report = Project(root).refresh_reference_sheet()
    assert not _read_sheet(root)
    assert "tables/ops/job_events.py" in repr(report)
    assert "tables/ops/jobs.py" in repr(report)
    assert 'jobs = Table("ops.jobs",' in repr(report)


def test_refresh_names_a_table_whose_columns_it_can_read_but_whose_write_failed(
        root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    broken = JOB_DAYS_FILE.split("def write()")[0] + '''def write() -> Statement:
    raise ValueError("Still working on the totals.")
'''
    _write(root, "tables/mart_dev/job_days.py", broken)
    report = Project(root).refresh_reference_sheet()
    assert len(_read_sheet(root)) == 6
    assert "Not recorded" in repr(report)
    assert "mart_dev.job_days: Still working on the totals." in repr(report)


def test_refresh_records_the_lineage_of_a_column_named_logic(root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    text = JOB_DAYS_FILE.replace('"job_id":', '"logic":')
    text = text.replace("import FROM", "import AS, FROM")
    text = text.replace("SELECT(job_events.job_id,", 'SELECT(AS(job_events.job_id, "logic"),')
    _write(root, "tables/mart_dev/job_days.py", text)
    Project(root).refresh_reference_sheet()
    with open(root / "admin/lineage/lineage_state.csv", encoding="utf-8", newline="") as rows:
        columns = [(row["table"], row["column"]) for row in csv.DictReader(rows)]
    assert ("mart_dev.job_days", "logic") in columns
    lineage.export_project_lineage(root)
    page, = (root / "admin/lineage").glob("*-project.md")
    assert "- Reads: ops.job_events" in page.read_text(encoding="utf-8")


def test_new_block_uses_the_projects_template_and_keeps_an_existing_block(root: Path) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    example = (root / "building_blocks" / "events_per_job.py").read_text(encoding="utf-8")
    assert "def events_per_job(" in example
    assert "from tables." in example
    assert "from references." not in example

    template = root / "admin" / "templates" / "building_block.py"
    template.write_text('"""<BLOCK> - mine."""\n', encoding="utf-8")
    project.new_block("runs_per_job")
    block = root / "building_blocks" / "runs_per_job.py"
    assert block.read_text(encoding="utf-8") == '"""runs_per_job - mine."""\n'

    block.write_text("# My changes\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        project.new_block("runs_per_job")
    assert block.read_text(encoding="utf-8") == "# My changes\n"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_what_a_template_in_another_encoding_makes_is_the_same_in_utf_8(
        root: Path, encoding: str) -> None:
    Project.start()
    made = {}
    for name in ["building_block", "scheduled_run"]:
        template = root / f"admin/templates/{name}.py"
        text = f"# Zoé\n{template.read_text(encoding='utf-8')}"
        template.write_text(text, encoding="utf-8")
        made[name] = text
    project = Project(root)
    project.new_block("events_per_job")
    project.new_scheduled_run("daily")
    block, notebook = [root / "building_blocks/events_per_job.py",
                       root / "scheduled_runs/daily/daily.ipynb"]
    before = block.read_text(encoding="utf-8"), notebooks.read_cells(notebook)
    block.unlink()
    notebook.unlink()
    notebook.parent.rmdir()

    first_line = "# -*- coding: cp1252 -*-\n" if encoding == "cp1252" else ""
    for name, text in made.items():
        template = root / f"admin/templates/{name}.py"
        template.write_bytes(f"{first_line}{text}".encode(encoding))
    project.new_block("events_per_job")
    project.new_scheduled_run("daily")

    assert (block.read_text(encoding="utf-8"), notebooks.read_cells(notebook)) == before


@pytest.mark.parametrize("name", [
    "runs-per-job", "ops.runs", "1st_block", 7, "class", "__init__",
])
def test_new_block_refuses_a_name_python_cant_import(root: Path, name: object) -> None:
    Project.start()
    with pytest.raises(ValueError, match="Python") as refusal:
        Project(root).new_block(name)  # type: ignore[arg-type]
    assert "add_references" not in str(refusal.value)
    assert not list((root / "building_blocks").glob("*.py"))


def test_new_block_says_how_to_restore_the_missing_template(root: Path) -> None:
    Project.start()
    (root / "admin/templates/building_block.py").unlink()
    with pytest.raises(FileNotFoundError, match="admin/templates/building_block.py") as refusal:
        Project(root).new_block("events_per_job")
    assert "`from sqlglot_composer import Project`" in str(refusal.value)
    assert "`Project.start()`" in str(refusal.value)
    assert not (root / "building_blocks/events_per_job.py").exists()


def test_remove_block_archives_each_file_and_frees_the_names(root: Path) -> None:
    Project.start()
    project = Project(root)
    names = ["events_per_job", "runs_per_job"]
    project.new_block(names)
    report = project.remove_block(names)
    for name in names:
        assert not (root / f"building_blocks/{name}.py").exists()
        archived, = (root / "admin/removed").glob(f"*-{name}.py")
        assert f"def {name}(" in archived.read_text(encoding="utf-8")
        assert archived.name in repr(report)
        assert archived.name in (root / "admin/log.csv").read_text(encoding="utf-8")
    assert not (root / "admin/registry.csv").exists()
    with pytest.raises(FileNotFoundError, match="events_per_job.py"):
        project.remove_block("events_per_job")
    project.new_block(names)


def test_archiving_a_reused_block_name_keeps_the_first_archive(
        root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def same_time() -> datetime.datetime:
        return datetime.datetime(2026, 10, 21, 9, 30)

    monkeypatch.setattr(unchecked, "now", same_time)
    Project.start()
    project = Project(root)
    path = _write(root, "building_blocks/weekly.py", "# First\n")
    project.remove_block("weekly")
    path.write_text("# Second\n", encoding="utf-8")
    report = project.remove_block("weekly")
    archive = root / "admin/removed/20261021-093000-weekly.py"
    second = root / "admin/removed/20261021-093000-2-weekly.py"
    assert archive.read_text(encoding="utf-8") == "# First\n"
    assert second.read_text(encoding="utf-8") == "# Second\n"
    assert second.name in repr(report)
    assert not path.exists()


@pytest.mark.parametrize("relative", [
    "tables/mart_dev/job_days.py",
    "building_blocks/weekly.py",
    "scheduled_runs/daily/daily.ipynb",
])
def test_remove_block_refuses_an_import_in_a_project_file(root: Path, relative: str) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    path = root / relative
    if path.suffix == ".ipynb":
        project.new_scheduled_run("daily")
        notebooks.write_notebook(path, [("code", "from building_blocks import (\n"
                                                  "    events_per_job,\n)")])
    else:
        _write(root, relative, "from building_blocks.events_per_job import events_per_job\n")
    with pytest.raises(ValueError, match=relative) as refusal:
        project.remove_block("events_per_job")
    assert "still imports building_blocks/events_per_job.py" in str(refusal.value)
    assert (root / "building_blocks/events_per_job.py").is_file()


@pytest.mark.parametrize(("relative", "line"), [
    ("building_blocks/weekly.py", "from .events_per_job import events_per_job"),
    ("building_blocks/weekly.py", "from . import events_per_job"),
    ("building_blocks/team/weekly.py", "from ..events_per_job import events_per_job"),
], ids=["name", "module", "from_a_folder_inside"])
def test_remove_block_refuses_a_block_another_block_imports_with_dots(
        root: Path, relative: str, line: str) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    _write(root, relative, f"{line}\n")
    with pytest.raises(ValueError, match=relative):
        project.remove_block("events_per_job")
    assert (root / "building_blocks/events_per_job.py").is_file()


def test_remove_block_finds_an_import_over_two_lines_in_a_cell_with_a_magic(
        root: Path) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    project.new_scheduled_run("daily")
    relative = "scheduled_runs/daily/daily.ipynb"
    notebooks.write_notebook(root / relative, [
        ("code", "%matplotlib inline\nfrom building_blocks.events_per_job import (\n"
                 "    events_per_job,\n)")])
    with pytest.raises(ValueError, match=relative):
        project.remove_block("events_per_job")
    assert (root / "building_blocks/events_per_job.py").is_file()


def test_remove_block_reads_another_block_in_the_encoding_it_names(root: Path) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    (root / "building_blocks/owners.py").write_bytes(
        "# -*- coding: cp1252 -*-\nOWNERS = ['Zoé']\n".encode("cp1252"))
    project.remove_block("events_per_job")
    assert not (root / "building_blocks/events_per_job.py").exists()


def test_remove_block_refuses_a_block_a_helper_beside_a_scheduled_run_imports(
        root: Path) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    helper = "scheduled_runs/daily/helper.py"
    _write(root, helper, "from building_blocks.events_per_job import events_per_job\n")
    with pytest.raises(ValueError, match=helper):
        project.remove_block("events_per_job")
    assert (root / "building_blocks/events_per_job.py").is_file()


def test_remove_block_passes_over_a_similar_name_and_a_comment(root: Path) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    _write(root, "tables/mart_dev/job_days.py",
           "# from building_blocks import events_per_job\n"
           "from building_blocks.events_per_job_v2 import events_per_job\n")
    project.remove_block("events_per_job")
    assert not (root / "building_blocks/events_per_job.py").exists()


def test_the_workbench_offers_optional_block_and_reference_sheet_actions(root: Path) -> None:
    Project.start()
    cells = notebooks.read_cells(root / "admin/workbench.ipynb")
    code = "\n".join(text for kind, text in cells if kind == "code")
    assert '# project.new_block("runs_per_job")' in code
    assert "# project.refresh_reference_sheet()" in code


# The one edit an action makes: a Decision line rewritten


def test_a_decision_line_is_rewritten_and_every_other_byte_kept(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", ODD_JOB_DAYS_FILE)
    before = path.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "KIND", "history")

    assert path.read_bytes() == before.replace(
        'KIND    =   "rebuilt"     #'.encode(), 'KIND    =   "history"     #'.encode())


def test_a_decision_line_with_no_spaces_keeps_its_spacing(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", ODD_JOB_DAYS_FILE)
    before = path.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "WRITE", "replace_partition")

    assert path.read_bytes() == before.replace(b"WRITE=None", b'WRITE="replace_partition"')


def test_a_decision_line_is_rewritten_in_a_file_with_windows_line_ends(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", ODD_JOB_DAYS_FILE, newline="\r\n")
    before = path.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "KIND", "history")

    after = path.read_bytes()
    assert after == before.replace(
        'KIND    =   "rebuilt"'.encode(), 'KIND    =   "history"'.encode())
    assert after.count(b"\r\n") == before.count(b"\r\n")


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["unix_lines", "windows_lines"])
def test_a_decision_rewritten_in_a_file_with_a_byte_order_mark_is_written_without_it(
        root: Path, newline: str) -> None:
    text = f'WRITE = None  # on the first line, beside the mark\n{JOB_EVENTS_FILE}'
    path = _write(root, "tables/ops/job_events.py", text, newline)
    without_the_mark = path.read_bytes()
    add_byte_order_mark(path)

    Project(root).write_decision("ops.job_events", "WRITE", "append")

    assert path.read_bytes() == without_the_mark.replace(b"WRITE = None", b'WRITE = "append"')


def test_a_decision_with_a_letter_the_files_encoding_lacks_is_written_in_utf_8(
        root: Path) -> None:
    path = _write(root, "tables/ops/job_events.py", "")
    code = f"# Zoé\nTEAM = None\n{JOB_EVENTS_FILE}"
    path.write_bytes(f"# -*- coding: cp1252 -*-\n{code}".encode("cp1252"))

    Project(root).write_decision("ops.job_events", "TEAM", "Łódź")

    assert path.read_text(encoding="utf-8") == code.replace("None", '"Łódź"', 1)


def test_a_rewritten_decision_is_what_the_file_gives_when_imported_again(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)

    Project(root).write_decision("mart_dev.job_days", "WRITE", "append")
    _forget_tables()

    module = importlib.import_module("tables.mart_dev.job_days")
    assert module.WRITE == "append"
    assert module.KIND == "rebuilt"


def test_a_decision_the_file_has_no_line_for_is_refused_and_the_file_kept(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    before = path.read_bytes()

    with pytest.raises(ValueError, match="PERIOD_END"):
        Project(root).write_decision("mart_dev.job_days", "PERIOD_END", "2026-09-30")

    assert path.read_bytes() == before


def test_a_name_not_upper_case_is_no_decision_line_and_is_refused(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    path = _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    before = path.read_bytes()

    with pytest.raises(ValueError, match="job_days"):
        Project(root).write_decision("mart_dev.job_days", "job_days", None)

    assert path.read_bytes() == before


def test_only_the_named_tables_file_is_rewritten(root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    prod = _write(root, "tables/mart_prod/job_days.py", _prod(JOB_DAYS_FILE))
    before = prod.read_bytes()

    Project(root).write_decision("mart_dev.job_days", "KIND", "history")

    assert prod.read_bytes() == before


# admin/databases.py: Dev and Prod, read as today


def test_the_dev_and_prod_settings_are_read_from_databases_py(root: Path) -> None:
    _write(root, "admin/databases.py", DATABASES_FILE)

    project = Project(root)

    assert project.dev == {"database": "mart_dev", "location_root": "/data/team/dev",
                           "run_as": "svc_team_dev"}
    assert project.prod == {"database": "mart_prod", "location_root": "/data/team/prod",
                            "run_as": "svc_team_prod"}


def test_a_database_given_as_its_name_alone_is_read_as_today(root: Path) -> None:
    _write(root, "admin/databases.py", 'DEV = "mart_dev"\nPROD = "mart_prod"\n')

    project = Project(root)

    assert project.dev == {"database": "mart_dev"}
    assert project.prod == {"database": "mart_prod"}


def test_a_setting_given_in_one_database_and_not_the_other_is_refused(root: Path) -> None:
    _write(root, "admin/databases.py",
           'DEV = {"database": "mart_dev", "run_as": "svc_team_dev"}\n'
           'PROD = {"database": "mart_prod"}\n')

    with pytest.raises(ValueError, match="run_as"):
        Project(root).dev


def test_database_settings_gives_a_databases_settings_in_a_project_of_9(
        root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    Project.start()
    _write(root, "admin/databases.py", DATABASES_FILE)
    monkeypatch.chdir(root / "admin")

    assert database_settings("mart_dev")["run_as"] == "svc_team_dev"
    assert database_settings("mart_prod.job_days")["location_root"] == "/data/team/prod"


@pytest.mark.parametrize("asked", ["MART_DEV", "mart_dev", "Mart_Dev.job_days"])
def test_a_database_in_capitals_is_found_by_its_name_in_any_letters(
        root: Path, monkeypatch: pytest.MonkeyPatch, asked: str) -> None:
    """Hive reads MART_DEV and mart_dev as one Database."""
    Project.start()
    _write(root, "admin/databases.py", DATABASES_FILE.replace('"mart_dev"', '"MART_DEV"'))
    monkeypatch.chdir(root / "admin")

    # Its name comes back as the file writes it.
    assert database_settings(asked) == {"database": "MART_DEV", "run_as": "svc_team_dev",
                                        "location_root": "/data/team/dev"}
    assert location_root(root, asked.partition(".")[0]) == "/data/team/dev"
    with pytest.raises(ValueError, match="neither your Dev Database, MART_DEV"):
        database_settings("mart_devs")


def test_database_settings_outside_a_project_names_the_file_a_project_of_9_has(
        root: Path) -> None:
    with pytest.raises(FileNotFoundError, match="outside a Project") as refused:
        database_settings("mart_dev")

    assert "admin/log.csv" in str(refused.value)


def test_write_decision_on_a_table_with_no_file_is_refused_naming_where_it_looked(
        root: Path) -> None:
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)

    with pytest.raises((ValueError, FileNotFoundError), match="What happened") as refused:
        Project(root).write_decision("mart_dev.slo", "KIND", "history")

    assert "tables/mart_dev/slo.py" in str(refused.value)


def test_a_database_with_no_name_is_refused_naming_it(root: Path) -> None:
    _write(root, "admin/databases.py", DATABASES_FILE.replace('"database": "mart_dev", ', ""))

    with pytest.raises(ValueError, match="DEV") as refused:
        Project(root).dev

    assert 'has no "database"' in str(refused.value)


def test_a_setting_that_isnt_text_is_refused_naming_it(root: Path) -> None:
    _write(root, "admin/databases.py", DATABASES_FILE.replace('"svc_team_dev"', "5"))

    with pytest.raises(ValueError, match="isn't text") as refused:
        Project(root).dev

    assert 'DEV["run_as"] is 5' in str(refused.value)


# A list of names, stopped or refused


def test_a_name_refused_in_a_list_keeps_those_before_it_and_says_how_to_run_the_rest(
        root: Path) -> None:
    Project.start()

    with pytest.raises(ValueError, match="class") as refused:
        Project(root).new_block(["a_block", "class", "b_block"])

    note = " ".join(refused.value.__notes__)
    assert "a_block" in note.split("Run the rest:")[0]
    assert 'project.new_block(["class", "b_block"])' in note.split("Run the rest:")[1]
    made = sorted(path.name for path in (root / "building_blocks").glob("*_block.py"))
    assert made == ["a_block.py"]


@pytest.mark.parametrize("names", [[], ["a_block", 5]], ids=["empty", "a number in it"])
def test_a_list_that_isnt_names_is_refused_and_makes_nothing(root: Path, names: list[object]
                                                             ) -> None:
    Project.start()

    with pytest.raises((TypeError, ValueError), match="What happened"):
        Project(root).new_block(names)  # type: ignore[arg-type]

    assert not (root / "building_blocks" / "a_block.py").exists()


# What the Reference sheet reads


def test_a_condition_on_two_columns_is_the_alias_of_neither(root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE +
           "same_id = equals(job_events.event_id, job_events.job_id)\n")

    Project(root).refresh_reference_sheet()

    assert [row["aliases"] for row in _read_sheet(root)] == ["", "", "", ""]


def test_a_type_written_with_angle_brackets_is_no_blank_and_is_in_the_sheet(
        root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py",
           JOB_EVENTS_FILE.replace('"minutes": "int"', '"minutes": "array<string>"'))

    Project(root).refresh_reference_sheet()

    assert [row["type"] for row in _read_sheet(root)] == [
        "bigint", "bigint", "array<string>", "string"]


def test_refreshing_a_table_with_no_file_is_refused_naming_where_it_looked(root: Path) -> None:
    Project.start()

    with pytest.raises(FileNotFoundError, match="tables/ops/jobs.py"):
        Project(root).refresh_reference_sheet("ops.jobs")

    assert not (root / "tables" / "reference_sheet.csv").exists()


# Building blocks


def test_remove_block_passes_over_a_notebook_jupyter_cant_read(root: Path) -> None:
    Project.start()
    project = Project(root)
    project.new_block("events_per_job")
    _write(root, "scheduled_runs/daily/daily.ipynb", "{ half a notebook")

    project.remove_block("events_per_job")

    assert not (root / "building_blocks/events_per_job.py").exists()


def test_a_new_block_filled_in_is_a_derived_table_a_tables_file_can_import(root: Path) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    Project(root).new_block("minutes_per_job")
    block = root / "building_blocks" / "minutes_per_job.py"
    text = block.read_text(encoding="utf-8")
    for blank, value in {"<SOURCE_DB>": "ops", "<SOURCE_TABLE>": "job_events",
                         "<GROUP_COLUMN>": "job_id", "<NUMBER_COLUMN>": "minutes",
                         "<TOTAL_NAME>": '"minutes"'}.items():
        text = text.replace(blank, value)
    block.write_text(text, encoding="utf-8")

    with project_on_the_path(root, ("tables", "building_blocks")):
        minutes_per_job = importlib.import_module("building_blocks.minutes_per_job")
        job_events = Project(root).table("ops.job_events")
        per_job = minutes_per_job.minutes_per_job(equals(job_events.dt, "2026-09-24"))

    assert repr(per_job) == "derived('minutes_per_job', columns: job_id, row_count, minutes)"


@pytest.mark.parametrize("is_a_package", [True, False])
def test_two_projects_open_in_one_notebook_each_give_their_own_tables(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, is_a_package: bool) -> None:
    monkeypatch.setattr(sys, "path", list(sys.path))
    projects = []
    for name, column in (("first", "job_id"), ("second", "team")):
        _write(tmp_path / name, f"tables/mart_dev/{name}_table.py",
               "from sqlglot_composer import Table\n\n"
               f'{name}_table = Table("mart_dev.{name}_table", '
               f'columns={{"{column}": "string"}})\n')
        _write(tmp_path / name, "tables/ops/shared.py",
               "from sqlglot_composer import Table\n\n"
               f'shared = Table("ops.shared", columns={{"{column}": "string"}})\n')
        if is_a_package:
            _write(tmp_path / name, "tables/__init__.py", "")
        projects.append(Project(tmp_path / name))
    first, second = projects

    held = first.table("mart_dev.first_table")
    assert repr(second.table("mart_dev.second_table")).endswith("columns: team)")
    assert repr(second.table("ops.shared")).endswith("columns: team)")
    assert repr(first.table("ops.shared")).endswith("columns: job_id)")
    assert repr(held.job_id)
    assert first.table("ops.shared") is first.table("ops.shared")
    _forget_tables()


# --- A folder that is no Project's (ticket 93) ------------------------------------------------

WRITES_A_FILE = {
    "refresh_reference_sheet": lambda opened: opened.refresh_reference_sheet(),
    "refresh_reference_sheet of a table":
        lambda opened: opened.refresh_reference_sheet("mart_dev.job_days"),
    "new_block": lambda opened: opened.new_block("dates"),
    "remove_block": lambda opened: opened.remove_block("dates"),
    "new_scheduled_run": lambda opened: opened.new_scheduled_run("nightly"),
    "collate_run_logs": lambda opened: opened.collate_run_logs(),
    "export_project_lineage": lambda opened: opened.export_project_lineage(),
    "export_lineage_difference": lambda opened: opened.export_lineage_difference(),
    "change_column": lambda opened: opened.change_column(
        "region", "string", from_table="ops.job_events", to="mart_dev.job_days"),
    "cancel_column_change": lambda opened: opened.cancel_column_change(),
    "write_decision":
        lambda opened: opened.write_decision("mart_dev.job_days", "KIND", "history"),
}


@pytest.mark.parametrize("action", WRITES_A_FILE.values(), ids=WRITES_A_FILE)
def test_an_action_that_writes_a_file_refuses_a_folder_that_is_no_projects(
        root: Path, monkeypatch: pytest.MonkeyPatch, action: Callable[[Project], object]
        ) -> None:
    Project.start()
    _write(root, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(root, "tables/mart_dev/job_days.py", JOB_DAYS_FILE)
    _write(root, "building_blocks/dates.py", "DAYS = 7\n")
    monkeypatch.chdir(root / "admin")
    before = tree_state(root)

    with pytest.raises(ValueError, match="isn't a Project's folder") as refused:
        action(Project("."))  # a slip: from a notebook in admin/, it is Project("..")

    said = str(refused.value)
    assert "admin/" in said
    assert "tables/" in said
    assert 'Project("..")' in said
    assert tree_state(root) == before


def test_check_and_the_refusals_say_the_same_of_a_folder_that_is_no_projects(
        root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    Project.start()
    monkeypatch.chdir(root / "admin")
    [said] = Project(".").check().lines
    with pytest.raises(ValueError, match="isn't a Project's folder") as refused:
        Project(".").export_project_lineage()
    where = "Give Project(...) the folder that holds admin/ and tables/"
    assert where in said
    assert where in " ".join(str(refused.value).split())
