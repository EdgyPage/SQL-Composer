"""The ALTERs that had no Admin statement: Toolbox 8.11, ticket 04.

The user: "I want to be able to do the maintenence level actions like ALTER, manage external
tables, etc." No admin function renamed a table, changed a column, set a location or added a
Partition. Now `project.rename_table` moves a Saved table's files to its new name and gives back
the ALTER TABLE ... RENAME TO; `admin.change_column`, `admin.set_location` and
`admin.add_partitions` each give an Admin statement. Each refuses a table that isn't one of the
user's Saved tables, naming unchecked_hive as the way to send it anyway; each shows what it
changes and what can't be undone before its Hive, and is logged when it runs.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module

import example_database
from sqlglot_composer import (
    Statement,
    Table,
    admin,
    all_of,
    equals,
    is_in,
    less_than,
    notebooks,
    run_execute,
    set_admin_log,
    show_hive,
    to_hive,
    unchecked_hive,
)

job_runs = example_database.job_runs
NOW = datetime.datetime(2026, 12, 3, 9, 30, 0)
FOLDER = "/data/your_team/mart.db/daily_runs"


def saved(columns: dict[str, str | None] | None = None,
          partitioned_by: list[str] | None = None, **more: object) -> Table:
    """mart.daily_runs, one of the user's Saved tables, partitioned by dt unless
    partitioned_by= says otherwise."""
    columns = columns or {"job_id": "bigint", "runs": "int", "dt": "string"}
    if partitioned_by is None:
        partitioned_by = ["dt"] if "dt" in columns else []
    return Table("mart.daily_runs", columns=columns, partitioned_by=partitioned_by or None,
                 location=FOLDER, **more)


def notes(s: Statement) -> str:
    """What show_hive prints before an Admin statement's Hive, as one line."""
    return " ".join(" ".join(s._admin_about).split())


def refusal(error: pytest.ExceptionInfo[BaseException]) -> str:
    return " ".join(str(error.value).split())


# --- Where they are ---------------------------------------------------------------------------


def test_the_new_functions_are_in_the_admin_module() -> None:
    for name in ("change_column", "set_location", "add_partitions"):
        assert name in admin.__all__
        assert name in (admin.__doc__ or "")


# --- A table that isn't one of the user's Saved tables ----------------------------------------


@pytest.mark.parametrize("make", [
    pytest.param(lambda t: admin.change_column(t, "status", name="state"), id="change_column"),
    pytest.param(lambda t: admin.set_location(t), id="set_location"),
    pytest.param(lambda t: admin.add_partitions(t, where=equals(t.dt, "2026-09-24")),
                 id="add_partitions"),
    pytest.param(lambda t: admin.drop_table(t), id="drop_table"),
])
def test_a_table_someone_else_owns_is_refused_naming_unchecked_hive(make: object) -> None:
    with pytest.raises(ValueError) as refused:
        make(job_runs)
    said = refusal(refused)
    assert "ops.job_runs, which isn't one of your Saved tables" in said
    assert "unchecked_hive(" in said


# --- change_column ----------------------------------------------------------------------------


def test_change_column_renames_a_column_keeping_its_type_with_cascade() -> None:
    change = admin.change_column(saved(), "runs", name="run_count")
    assert to_hive(change) == (
        "ALTER TABLE mart.daily_runs CHANGE COLUMN runs run_count INT CASCADE")
    said = notes(change)
    assert said.startswith('admin.change_column(mart.daily_runs, "runs", name="run_count") '
                           "renames the column runs of mart.daily_runs to run_count")
    assert "CASCADE" in said
    assert "Check first: DESCRIBE mart.daily_runs" in said


def test_change_column_widens_a_type_and_writes_no_cascade_without_partitions() -> None:
    whole = saved(columns={"job_id": "bigint", "runs": "int"})
    assert to_hive(admin.change_column(whole, "runs", type="bigint")) == (
        "ALTER TABLE mart.daily_runs CHANGE COLUMN runs runs BIGINT")
    assert to_hive(admin.change_column(whole, "runs", name="run_count", type="string")) == (
        "ALTER TABLE mart.daily_runs CHANGE COLUMN runs run_count STRING")
    assert to_hive(admin.change_column(whole, "runs", type="decimal(12,2)")) == (
        "ALTER TABLE mart.daily_runs CHANGE COLUMN runs runs DECIMAL(12, 2)")


@pytest.mark.parametrize(("old", "new"), [("bigint", "int"), ("string", "bigint"),
                                          ("date", "timestamp"), ("double", "decimal(10,2)"),
                                          ("decimal(12,2)", "decimal(10,2)"),
                                          ("decimal(12,4)", "decimal(14,2)")])
def test_change_column_refuses_a_type_change_hive_3_refuses(old: str, new: str) -> None:
    t = saved(columns={"job_id": "bigint", "runs": old, "dt": "string"})
    with pytest.raises(ValueError) as refused:
        admin.change_column(t, "runs", type=new)
    said = refusal(refused)
    assert "hive.metastore.disallow.incompatible.col.type.changes" in said
    for step in ("purge=True", "admin.set_properties(daily_runs)",
                 "admin.drop_table(daily_runs)", "create_table(daily_runs)", "write"):
        assert step in said
    assert "unchecked_hive(" in said


@pytest.mark.parametrize(("change", "says"), [
    ({"column": "dt", "name": "day"}, "dt is one of mart.daily_runs's partition columns"),
    ({"column": "fails", "name": "failures"}, "mart.daily_runs has no column fails"),
    ({"column": "runs"}, "was given neither name= nor type="),
    ({"column": "runs", "name": "job_id"}, "mart.daily_runs has a column job_id already"),
    ({"column": "runs", "name": "run count"}, "'run count' isn't a column's name"),
    ({"column": "runs", "type": "integer"}, "runs's type 'integer'"),
    ({"column": "runs", "name": "runs", "type": "int"}, "would change nothing"),
    ({"column": "runs", "name": 5}, "5 isn't a column's name"),
], ids=["a partition column", "no such column", "nothing to change", "a name taken",
        "a name with a space", "a type Hive hasn't", "the same name and type",
        "a name that isn't text"])
def test_change_column_refuses_what_it_cant_change(change: dict[str, str], says: str) -> None:
    column = change.pop("column")
    with pytest.raises(ValueError) as refused:
        admin.change_column(saved(), column, **change)
    assert says in refusal(refused)


def test_change_column_refuses_a_column_whose_type_isnt_known() -> None:
    t = saved(columns={"job_id": "bigint", "runs": None, "dt": "string"})
    with pytest.raises(ValueError, match="runs has no type in the Table reference"):
        admin.change_column(t, "runs", type="bigint")


# --- set_location -----------------------------------------------------------------------------


def test_set_location_points_a_table_with_no_partitions_at_its_own_folder() -> None:
    whole = saved(columns={"job_id": "bigint", "runs": "int"})
    change = admin.set_location(whole)
    assert to_hive(change) == f"ALTER TABLE mart.daily_runs SET LOCATION '{FOLDER}'"
    said = notes(change)
    assert f"read its files from {FOLDER} from now on" in said
    assert "No file moves" in said
    assert "Check first: DESCRIBE FORMATTED mart.daily_runs" in said


def test_set_location_refuses_a_table_with_partitions_naming_the_move() -> None:
    with pytest.raises(ValueError) as refused:
        admin.set_location(saved())
    said = refusal(refused)
    assert "has Partitions" in said
    assert "admin.move_to_own_folder(daily_runs, query=query)" in said


# --- add_partitions ---------------------------------------------------------------------------


def test_add_partitions_adds_one_at_its_own_folder() -> None:
    t = saved()
    adding = admin.add_partitions(t, where=equals(t.dt, "2026-09-24"))
    assert to_hive(adding) == (
        "ALTER TABLE mart.daily_runs ADD IF NOT EXISTS\n"
        f"  PARTITION(dt = '2026-09-24') LOCATION '{FOLDER}/dt=2026-09-24'")
    said = notes(adding)
    assert "adds the Partition dt=2026-09-24 to mart.daily_runs" in said
    assert "No file is written or moved" in said
    assert "Check first: SHOW PARTITIONS mart.daily_runs" in said


def test_add_partitions_adds_each_partition_where_picks() -> None:
    t = saved(columns={"job_id": "bigint", "region": "string", "dt": "string"},
              partitioned_by=["region", "dt"])
    adding = admin.add_partitions(t, where=[is_in(t.dt, ["2026-09-24", "2026-09-25"]),
                                            equals(t.region, "EU")])
    assert to_hive(adding) == (
        "ALTER TABLE mart.daily_runs ADD IF NOT EXISTS\n"
        f"  PARTITION(region = 'EU', dt = '2026-09-24') "
        f"LOCATION '{FOLDER}/region=EU/dt=2026-09-24'"
        "\n"
        f"  PARTITION(region = 'EU', dt = '2026-09-25') "
        f"LOCATION '{FOLDER}/region=EU/dt=2026-09-25'")
    assert to_hive(admin.add_partitions(t, where=all_of(equals(t.region, "EU"),
                                                        equals(t.dt, "2026-09-24")))
                   ).endswith(f"LOCATION '{FOLDER}/region=EU/dt=2026-09-24'")


def test_add_partitions_takes_a_location_and_writes_a_value_as_hive_names_its_folder() -> None:
    t = saved()
    assert to_hive(admin.add_partitions(t, where=equals(t.dt, "2026-09-24"),
                                        location="/data/landed/2026-09-24")).endswith(
        "PARTITION(dt = '2026-09-24') LOCATION '/data/landed/2026-09-24'")
    # Hive escapes a few characters in a Partition's folder name, such as : and /.
    assert to_hive(admin.add_partitions(t, where=equals(t.dt, "2026/09/24 06:00"))).endswith(
        f"LOCATION '{FOLDER}/dt=2026%2F09%2F24 06%3A00'")


@pytest.mark.parametrize(("where", "says"), [
    (lambda t: equals(t.runs, 3), "daily_runs.runs isn't one of mart.daily_runs's partition"),
    (lambda t: less_than(t.dt, "2026-09-24"),
     "ADD PARTITION names each Partition by its value"),
    (lambda t: [equals(t.dt, "2026-09-24"), equals(t.dt, "2026-09-25")],
     "gives dt twice"),
    (lambda t: equals(job_runs.dt, "2026-09-24"), "job_runs.dt isn't a column of daily_runs"),
    (lambda t: is_in(t.dt, ["2026-09-24", ""]), 'dt is given the empty value ""'),
], ids=["not a partition column", "a comparison", "a column twice", "another table's column",
        "an empty value"])
def test_add_partitions_refuses_what_add_partition_cant_take(where: object, says: str) -> None:
    t = saved()
    with pytest.raises(ValueError) as refused:
        admin.add_partitions(t, where=where(t))
    assert says in refusal(refused)


def test_add_partitions_needs_every_partition_column() -> None:
    t = saved(columns={"job_id": "bigint", "region": "string", "dt": "string"},
              partitioned_by=["region", "dt"])
    with pytest.raises(ValueError, match="where= gives no value for region"):
        admin.add_partitions(t, where=equals(t.dt, "2026-09-24"))


def test_add_partitions_refuses_one_location_for_several_and_a_table_with_none() -> None:
    t = saved()
    with pytest.raises(ValueError, match="location= is one folder, for one Partition"):
        admin.add_partitions(t, where=is_in(t.dt, ["2026-09-24", "2026-09-25"]),
                             location="/data/landed")
    whole = saved(columns={"job_id": "bigint", "runs": "int"})
    with pytest.raises(ValueError, match="whose Table reference has no partitioned_by="):
        admin.add_partitions(whole, where=equals(whole.job_id, 3))


# --- Each runs like any Admin statement, and is logged ----------------------------------------


def test_each_goes_to_execute_and_is_logged(tmp_path: Path) -> None:
    log = set_admin_log(tmp_path / "admin_log.md")
    t = saved()
    whole = saved(columns={"job_id": "bigint", "runs": "int"})
    sent = []
    for change in (admin.change_column(t, "runs", type="bigint"), admin.set_location(whole),
                   admin.add_partitions(t, where=equals(t.dt, "2026-09-24"))):
        assert run_execute(change, sent.append) is None
    assert [hive.split(" ADD ")[0].split(" SET ")[0].split(" CHANGE ")[0] for hive in sent] == [
        "ALTER TABLE mart.daily_runs"] * 3
    text = log.read_text(encoding="utf-8")
    assert '- Call: `admin.change_column(mart.daily_runs, "runs", type="bigint")`' in text
    assert "- Call: `admin.set_location(mart.daily_runs)`" in text
    assert ("- Call: `admin.add_partitions(mart.daily_runs, where=equals(daily_runs.dt, "
            '"2026-09-24"))`') in text
    assert text.count("- Result: worked") == 3


def test_show_hive_prints_the_notes_first() -> None:
    lines = show_hive(admin.set_location(saved(columns={"job_id": "bigint"}))).splitlines()
    assert lines[-1].startswith("ALTER TABLE mart.daily_runs SET LOCATION")
    assert all(line.startswith("-- ") for line in lines[:-1])


# --- unchecked_hive's notes name each ---------------------------------------------------------


@pytest.mark.parametrize(("text", "function"), [
    ("ALTER TABLE mart.daily_runs RENAME TO mart.day_runs", "project.rename_table("),
    ("ALTER TABLE mart.daily_runs CHANGE COLUMN runs run_count bigint",
     "admin.change_column("),
    ("alter table mart.daily_runs change runs runs bigint cascade", "admin.change_column("),
    ("ALTER TABLE mart.daily_runs SET LOCATION '/data/x'", "admin.set_location("),
    ("ALTER TABLE mart.daily_runs ADD IF NOT EXISTS PARTITION (dt='2026-09-24')",
     "admin.add_partitions("),
    ("ALTER TABLE mart.daily_runs ADD PARTITION (dt='2026-09-24')", "admin.add_partitions("),
], ids=["rename", "change column", "change", "set location", "add if not exists partition",
        "add partition"])
def test_an_unchecked_alter_is_noted_with_the_function_that_does_it(text: str,
                                                                    function: str) -> None:
    with pytest.warns(UserWarning) as noted:
        unchecked_hive(text)
    assert function in str(noted[0].message)


@pytest.mark.parametrize("text", [
    "ALTER TABLE mart.daily_runs PARTITION (dt='a') RENAME TO PARTITION (dt='b')",
    "ALTER TABLE mart.daily_runs PARTITION (dt='a') SET LOCATION '/data/x'",
    "ALTER TABLE mart.daily_runs PARTITION (dt='a') CHANGE COLUMN runs runs bigint",
], ids=["rename", "set location", "change column"])
def test_a_partitions_own_alter_by_hand_names_no_function(text: str) -> None:
    with pytest.warns(UserWarning) as noted:
        unchecked_hive(text)
    assert "no admin function does that job yet" in str(noted[0].message)


# --- Outside a Project ------------------------------------------------------------------------


def test_change_column_outside_a_project_says_which_line_to_change(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    said = notes(admin.change_column(saved(), "runs", name="run_count", type="bigint"))
    assert 'its line as "run_count": "bigint"' in said


# --- Goes with the old shell: ticket 28 deletes from here down --------------------------------

from sqlglot_composer import project, project_files  # noqa: E402  the old shell


def test_rename_table_is_a_project_action() -> None:
    assert callable(project.rename_table)


OPS_JOB_RUNS = '''from sqlglot_composer import Table

job_runs = Table("ops.job_runs", columns={"run_id": "bigint", "job_id": "bigint",
                                          "dt": "string"}, partitioned_by=["dt"])
'''


def _reference(short: str, location: str | None) -> str:
    """A filled Table reference of mart.<short>."""
    where = f'"{location}"' if location else "None"
    return (f'"""mart.{short} - one row per job and day."""\n\n'
            "from sqlglot_composer import Table\n\n"
            f"{short} = Table(\n"
            f'    "mart.{short}",\n'
            '    columns={\n        "job_id": "bigint",\n        "runs": "bigint",\n'
            '        "dt": "string",\n    },\n'
            '    partitioned_by=["dt"],\n'
            '    key=["job_id", "dt"],\n'
            f"    location={where},\n)\n")


def _fill(notebook: Path, fills: dict[str, str]) -> None:
    """Fill each <...> of a Table notebook new_table made."""
    cells = []
    for kind, text in notebooks.read_cells(notebook):
        for placeholder, value in fills.items():
            text = text.replace(placeholder, value)
        cells.append((kind, text))
    notebook.write_bytes(notebooks.notebook_bytes(cells))


@pytest.fixture
def in_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project holding mart.daily_runs, read by mart.team_runs, a Building block and a
    Scheduled run, the time pinned."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    forget_the_projects_modules()
    project.start()
    (tmp_path / "references" / "ops__job_runs.py").write_text(OPS_JOB_RUNS, encoding="utf-8")
    project.register("ops.job_runs")
    for short, source, column in (("daily_runs", ("ops__job_runs", "job_runs"), "job_id"),
                                  ("team_runs", ("mart__daily_runs", "daily_runs"), "runs")):
        project.new_table(f"mart.{short}")
        (tmp_path / "references" / f"mart__{short}.py").write_text(
            _reference(short, f"/data/your_team/mart.db/{short}"), encoding="utf-8")
        _fill(tmp_path / "tables" / f"mart__{short}" / f"mart__{short}.ipynb", {
            "<SOURCE_NAME>": source[0], "<SOURCE_TABLE>": source[1],
            "<READS>": f'equals({source[1]}.dt, "2026-09-24")', "<GROUP_COLUMN>": column,
            "<COUNT_NAME>": '"runs"', "<PARTITION_COLUMN>": "dt"})
    (tmp_path / "tables" / "mart__team_runs" / "mart__team_runs.hql").write_text(
        "INSERT OVERWRITE TABLE mart.team_runs PARTITION(dt)\nSELECT daily_runs.runs\n"
        "FROM mart.daily_runs AS daily_runs\n", encoding="utf-8")
    (tmp_path / "building_blocks" / "late_days.py").write_text(
        "from sqlglot_composer import equals\n"
        "from references.mart__daily_runs import daily_runs\n\n"
        'LATE = equals(daily_runs.dt, "2026-09-24")\n', encoding="utf-8")
    weekly = tmp_path / "scheduled_runs" / "weekly"
    weekly.mkdir()
    (weekly / "weekly.ipynb").write_bytes(notebooks.notebook_bytes([
        ("code", "from references import mart\n\nprint(mart.daily_runs.runs)")]))
    return tmp_path


def every_file(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*")) if path.is_file()
            and "__pycache__" not in path.parts}


def logic_of(root: Path, stem: str) -> str:
    notebook = root / "tables" / stem / f"{stem}.ipynb"
    return next(text for _, text in notebooks.read_cells(notebook)
                if text.startswith("# logic"))


def test_rename_table_moves_its_files_and_gives_back_the_alter(in_project: Path) -> None:
    root = in_project
    rename = project.rename_table("mart.daily_runs", "mart.day_runs")
    assert isinstance(rename, Statement)
    assert to_hive(rename) == "ALTER TABLE mart.daily_runs RENAME TO mart.day_runs"
    # Its Table reference and Table folder, at the new name; the old ones archived.
    reference = (root / "references" / "mart__day_runs.py").read_text(encoding="utf-8")
    assert 'day_runs = Table(\n    "mart.day_runs",' in reference
    # Its files stay where they are: the rename moves none of them.
    assert 'location="/data/your_team/mart.db/daily_runs"' in reference
    assert not (root / "references" / "mart__daily_runs.py").exists()
    assert not (root / "tables" / "mart__daily_runs").exists()
    removed = root / "admin" / "removed"
    assert (removed / "20261203-093000-mart__daily_runs.py").is_file()
    assert (removed / "20261203-093000-mart__daily_runs" / "mart__daily_runs.ipynb").is_file()
    assert "from references.mart__day_runs import day_runs" in logic_of(root, "mart__day_runs")
    # Every file that reads it, followed.
    logic = logic_of(root, "mart__team_runs")
    assert "from references.mart__day_runs import day_runs" in logic
    assert 'equals(day_runs.dt, "2026-09-24")' in logic
    assert "daily_runs" not in logic
    assert "FROM mart.day_runs AS" in (root / "tables" / "mart__team_runs"
                                        / "mart__team_runs.hql").read_text(encoding="utf-8")
    block = (root / "building_blocks" / "late_days.py").read_text(encoding="utf-8")
    assert ("from references.mart__day_runs import day_runs\n\n"
            "LATE = equals(day_runs.dt") in block
    run = notebooks.read_cells(root / "scheduled_runs" / "weekly" / "weekly.ipynb")
    assert run[0][1] == "from references import mart\n\nprint(mart.day_runs.runs)"
    # The Database module, the registry and the Admin log.
    database = (root / "references" / "mart.py").read_text(encoding="utf-8")
    assert "from references.mart__day_runs import day_runs" in database
    assert "daily_runs" not in database
    rows = {(row["kind"], row["table"]): row["removed_at"]
            for row in project_files.Registry(root).rows}
    assert rows[("table_folder", "mart.daily_runs")] == "2026-12-03 09:30:00"
    assert rows[("reference", "mart.daily_runs")] == "2026-12-03 09:30:00"
    assert rows[("table_folder", "mart.day_runs")] == ""
    assert rows[("reference", "mart.day_runs")] == ""
    log = (root / "admin" / "admin_log.md").read_text(encoding="utf-8")
    assert '- Call: `project.rename_table("mart.daily_runs", "mart.day_runs")`' in log
    assert "Project action" in log
    # The Lineage state follows, recorded at its end.
    state = (root / "admin" / "lineage" / "lineage_state.csv").read_text(encoding="utf-8")
    assert "mart.day_runs" in state
    # Its notes: what moved, that its files stay, and what to send.
    said = notes(rename)
    assert "renamed its files: references/mart__day_runs.py" in said
    assert "tables/mart__team_runs/mart__team_runs.ipynb" in said
    assert "building_blocks/late_days.py" in said
    assert "scheduled_runs/weekly/weekly.ipynb" in said
    assert f"Its files stay in {FOLDER}" in said
    assert 'project.rename_table("mart.day_runs", "mart.daily_runs")' in said
    assert "Check first: SHOW TABLES IN mart LIKE 'day_runs'" in said


def test_the_rename_it_gives_back_goes_to_execute_and_is_logged(in_project: Path) -> None:
    rename = project.rename_table("mart.daily_runs", "mart.day_runs")
    sent = []
    run_execute(rename, sent.append)
    assert sent == ["ALTER TABLE mart.daily_runs RENAME TO mart.day_runs"]
    log = (in_project / "admin" / "admin_log.md").read_text(encoding="utf-8")
    assert log.count('`project.rename_table("mart.daily_runs", "mart.day_runs")`') == 2
    assert "Admin statement" in log


@pytest.mark.parametrize(("old", "new", "says"), [
    ("mart.daily_runs", "mart.team_runs", "mart.team_runs has a Table reference already"),
    ("mart.daily_runs", "ops.daily_runs", "renames a table within its own Database"),
    ("mart.daily_runs", "mart.daily_runs", "is the name it has"),
    ("mart.weekly_runs", "mart.week_runs", "there is no references/mart__weekly_runs.py"),
    ("mart.daily_runs", "mart.day runs", "'mart.day runs' isn't a table's name"),
], ids=["a name taken", "another Database", "the same name", "no Table reference",
        "not a name"])
def test_rename_table_refuses_and_writes_nothing(in_project: Path, old: str, new: str,
                                                 says: str) -> None:
    before = every_file(in_project)
    with pytest.raises((ValueError, FileNotFoundError)) as refused:
        project.rename_table(old, new)
    assert says in refusal(refused)
    assert every_file(in_project) == before


def test_rename_table_refuses_a_table_that_isnt_yours_naming_unchecked_hive(
        in_project: Path) -> None:
    (in_project / "references" / "mart__team_runs.py").write_text(
        _reference("team_runs", None), encoding="utf-8")
    before = every_file(in_project)
    with pytest.raises(ValueError) as refused:
        project.rename_table("mart.team_runs", "mart.teams")
    said = refusal(refused)
    assert "isn't one of your Saved tables" in said
    assert "unchecked_hive(" in said
    assert every_file(in_project) == before


def test_a_rename_is_undone_in_the_same_python(in_project: Path) -> None:
    # The renamed Table reference and the rename back each take the folder the old name had.
    project.rename_table("mart.daily_runs", "mart.day_runs")
    assert project.table_reference("mart.day_runs")._location == FOLDER
    back = project.rename_table("mart.day_runs", "mart.daily_runs")
    assert to_hive(back) == "ALTER TABLE mart.day_runs RENAME TO mart.daily_runs"
    assert project.table_reference("mart.daily_runs")._location == FOLDER


def test_rename_table_refuses_a_promoted_table(in_project: Path) -> None:
    promoted = in_project / "admin" / "workflows" / "promote" / "promoted.json"
    promoted.parent.mkdir(parents=True, exist_ok=True)
    promoted.write_text('{"mart_prod.daily_runs": {"dev": "mart.daily_runs", "files": {}, '
                        '"seeded": false}}', encoding="utf-8")
    before = every_file(in_project)
    with pytest.raises(ValueError, match="promote's record ties mart.daily_runs"):
        project.rename_table("mart.daily_runs", "mart.day_runs")
    assert every_file(in_project) == before


def test_change_column_writes_the_table_reference_and_names_the_notebooks_naming_it(
        in_project: Path) -> None:
    root = in_project
    team_runs = root / "tables" / "mart__team_runs" / "mart__team_runs.ipynb"
    notebook_before = team_runs.read_bytes()
    t = project.table_reference("mart.daily_runs")
    change = admin.change_column(t, "runs", name="run_count")
    reference = (root / "references" / "mart__daily_runs.py").read_text(encoding="utf-8")
    assert '"run_count": "bigint",' in reference
    assert '"runs"' not in reference
    said = notes(change)
    assert "Wrote references/mart__daily_runs.py's line for runs again" in said
    # The Lineage state follows the Table reference, recorded as the call.
    state = (root / "admin" / "lineage" / "lineage_state.csv").read_text(encoding="utf-8")
    assert 'admin.change_column(mart.daily_runs, ""runs"", name=""run_count"")' in state
    assert "tables/mart__team_runs/mart__team_runs.ipynb" in said
    assert "scheduled_runs/weekly/weekly.ipynb" in said
    assert "tables/mart__daily_runs/mart__daily_runs.ipynb" in said
    assert "building_blocks/late_days.py" not in said
    # The notebooks are named, never written.
    assert team_runs.read_bytes() == notebook_before
    # Made again from the same Table reference, it finds its line written already.
    again = admin.change_column(t, "runs", name="run_count")
    assert "already" in notes(again)
