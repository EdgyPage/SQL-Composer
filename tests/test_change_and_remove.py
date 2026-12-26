"""change and remove in 9 (toolbox-9-build ticket 12, B6 and B14; spec stories 17 and 19).

`job_days.change(execute, ...)` makes each change 8.11's change_a_saved_table Workflow made, as
one action on the table: a column added (`add_columns=`), renamed (`rename=`) or retyped
(`retype=`), editing the columns in the table's own file and sending the ALTER through your
execute, with CASCADE; a Partition added (`add_partitions=`); and the table dropped
(`drop_table=True`), its data purged with it. It shows each edit and the Hive before it sends,
records the Lineage state and says what it did.

`job_days.remove()` moves the table's files into `admin/removed/`, as 8.11's remove_table did,
deleting nothing, and records the Lineage state.

`job_days.create(execute)` makes the table in the warehouse the first time (ticket 40, B14).

The tests write a Project on disk, import each table's file as Python does, call the method
with an execute that keeps what it is sent, and read back the files and what is printed.
"""

from __future__ import annotations

import contextlib
import csv
import importlib
import json
import sys
import tokenize
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from conftest import add_byte_order_mark

from sqlglot_composer import equals, notebooks, to_hive
from sqlglot_composer.project import Project
from sqlglot_composer.project_shared import NOT_RECORDED
from sqlglot_composer.saved_tables import SavedTable

DATABASES_FILE = '''"""databases - the settings of the two Databases you own."""

DEV = {"database": "mart_dev", "location_root": "/data/team/dev"}
PROD = {"database": "mart_prod", "location_root": "/data/team/prod"}
'''

JOB_EVENTS_FILE = '''"""ops.job_events - one row per event of a run."""
from sqlglot_composer.saved_tables import Table

job_events = Table(
    "ops.job_events",
    columns={"event_id": "bigint", "job_id": "bigint", "event_type": "string",
             "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["event_id"],
)
'''

JOB_DAYS_FILE = '''"""mart_dev.job_days - one row per job and day: its events and minutes."""
from sqlglot_composer import (
    AS, FROM, GROUP_BY, INSERT_OVERWRITE, SELECT, WHERE, Statement, count_rows,
    create_table, equals, statement, sum_of,
)
from sqlglot_composer.saved_tables import SavedTable
from tables.ops.job_events import job_events

job_days = SavedTable(
    "mart_dev.job_days",
    columns={"job_id": "bigint", "events": "bigint", "minutes": "int", "dt": "string"},
    partitioned_by=["dt"],
    key=["job_id", "dt"],
    location="/data/team/dev/mart_dev.db/job_days",
)

KIND = "rebuilt"
WRITE = None

DAY = "2026-09-24"


def create() -> Statement:
    return create_table(job_days, may_exist=True)


def preview() -> Statement:
    return statement(
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    )


def write() -> Statement:
    return statement(
        INSERT_OVERWRITE(job_days),
        SELECT(job_events.job_id, AS(count_rows(), "events"),
               AS(sum_of(job_events.minutes), "minutes"), job_events.dt),
        FROM(job_events),
        WHERE(equals(job_events.dt, DAY)),
        GROUP_BY(job_events.job_id, job_events.dt),
    )
'''

FILE = "tables/mart_dev/job_days.py"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project folder on Python's path, as a notebook in it has it, with its Dev and Prod
    Databases filled in, its source table and the Saved table mart_dev.job_days; its `tables`
    package forgotten afterwards, so each test imports its own."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _write(tmp_path, "admin/databases.py", DATABASES_FILE)
    _write(tmp_path, "tables/ops/job_events.py", JOB_EVENTS_FILE)
    _write(tmp_path, FILE, JOB_DAYS_FILE)
    yield tmp_path
    _forget_the_tables()


def _forget_the_tables() -> None:
    for name in [each for each in sys.modules
                 if each.split(".")[0] in ("tables", "building_blocks")]:
        del sys.modules[name]
    importlib.invalidate_caches()


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    importlib.invalidate_caches()
    return path


def _job_days() -> SavedTable:
    """mart_dev.job_days, imported from its file afresh, as the Project imports it."""
    _forget_the_tables()
    table = Project(Path.cwd()).table("mart_dev.job_days")
    assert isinstance(table, SavedTable)
    return table


def _create_hive() -> str:
    """The Hive of the create() in job_days.py as it is on disk now."""
    _job_days()
    return to_hive(sys.modules["tables.mart_dev.job_days"].create())


def _keeping(sent: list[str]) -> Callable[[str], None]:
    """An execute that keeps each Hive it is sent, in order."""
    return sent.append


def _logic_of(text: str) -> str:
    """A table file's text from its Decision lines on: what no column change edits."""
    return text[text.index("KIND = "):]


def _lineage_state_rows(project: Path) -> list[dict[str, str]]:
    state = project / "admin" / "lineage" / "lineage_state.csv"
    assert state.exists()
    with state.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


# --- A column added ---------------------------------------------------------------------------


def test_a_column_added_is_sent_as_add_columns_with_cascade(project: Path) -> None:
    sent: list[str] = []

    _job_days().change(_keeping(sent), add_columns={"fails": "bigint"})

    hive = "\n".join(sent)
    assert "ALTER TABLE mart_dev.job_days ADD COLUMNS" in hive
    assert "fails BIGINT" in hive
    assert "CASCADE" in hive


def test_a_column_added_is_written_into_the_tables_file(project: Path) -> None:
    _job_days().change(_keeping([]), add_columns={"fails": "bigint"})

    assert "fails BIGINT" in _create_hive()


def test_a_column_added_leaves_the_logic_of_the_file_as_it_was(project: Path) -> None:
    _job_days().change(_keeping([]), add_columns={"fails": "bigint"})

    assert _logic_of((project / FILE).read_text(encoding="utf-8")) == _logic_of(JOB_DAYS_FILE)


# --- A column renamed or retyped --------------------------------------------------------------


def test_a_column_renamed_is_sent_as_change_column_with_cascade(project: Path) -> None:
    sent: list[str] = []

    _job_days().change(_keeping(sent), rename={"events": "event_count"})

    assert any("ALTER TABLE mart_dev.job_days CHANGE COLUMN events event_count BIGINT CASCADE"
               in hive for hive in sent)


def test_a_column_renamed_is_written_into_the_tables_file(project: Path) -> None:
    _job_days().change(_keeping([]), rename={"events": "event_count"})

    hive = _create_hive()
    assert "event_count BIGINT" in hive
    assert "events BIGINT" not in hive


def test_a_column_retyped_is_sent_as_change_column_with_cascade(project: Path) -> None:
    sent: list[str] = []

    _job_days().change(_keeping(sent), retype={"minutes": "bigint"})

    assert any("ALTER TABLE mart_dev.job_days CHANGE COLUMN minutes minutes BIGINT CASCADE"
               in hive for hive in sent)


def test_a_column_retyped_is_written_into_the_tables_file(project: Path) -> None:
    _job_days().change(_keeping([]), retype={"minutes": "bigint"})

    hive = _create_hive()
    assert "minutes BIGINT" in hive
    assert "minutes INT" not in hive


def test_no_column_change_drops_the_table_or_a_partition(project: Path) -> None:
    sent: list[str] = []
    job_days = _job_days()

    job_days.change(_keeping(sent), add_columns={"fails": "bigint"})
    job_days.change(_keeping(sent), rename={"events": "event_count"})

    assert sent
    assert not any("DROP" in hive.upper() for hive in sent)


def test_a_column_to_rename_the_table_does_not_have_is_refused_and_nothing_sent(
        project: Path) -> None:
    sent: list[str] = []

    with pytest.raises(ValueError, match="no_such_column"):
        _job_days().change(_keeping(sent), rename={"no_such_column": "other"})

    assert sent == []
    assert (project / FILE).read_text(encoding="utf-8") == JOB_DAYS_FILE


# --- A Partition added ------------------------------------------------------------------------


def test_a_partition_added_is_sent_as_add_partition(project: Path) -> None:
    sent: list[str] = []
    job_days = _job_days()

    job_days.change(_keeping(sent), add_partitions=equals(job_days.dt, "2026-09-25"))

    hive = "\n".join(sent)
    assert "ALTER TABLE mart_dev.job_days ADD IF NOT EXISTS" in hive
    assert "PARTITION(dt = '2026-09-25')" in hive


def test_a_partition_added_leaves_the_tables_file_as_it_was(project: Path) -> None:
    job_days = _job_days()

    job_days.change(_keeping([]), add_partitions=equals(job_days.dt, "2026-09-25"))

    assert (project / FILE).read_text(encoding="utf-8") == JOB_DAYS_FILE


# --- The table dropped ------------------------------------------------------------------------


def test_a_table_dropped_is_sent_as_drop_table_purging_its_data(project: Path) -> None:
    sent: list[str] = []

    _job_days().change(_keeping(sent), drop_table=True)

    hive = "\n".join(sent)
    assert "DROP TABLE" in hive
    assert "mart_dev.job_days" in hive
    assert "purge" in hive.lower()


# --- What change shows, records and says ------------------------------------------------------


def test_change_shows_the_edit_and_its_hive_before_it_sends(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    shown_before_sending: list[str] = []

    def execute(hive: str) -> None:
        shown_before_sending.append(capsys.readouterr().out)

    _job_days().change(execute, add_columns={"fails": "bigint"})

    assert shown_before_sending
    first = shown_before_sending[0]
    assert "ADD COLUMNS" in first
    assert FILE in first
    assert "fails" in first


def test_change_records_the_lineage_state(project: Path) -> None:
    _job_days().change(_keeping([]), add_columns={"fails": "bigint"})

    rows = _lineage_state_rows(project)
    assert any("change(" in row["recorded_by"] for row in rows)


def test_change_says_what_it_did(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days()
    capsys.readouterr()

    job_days.change(_keeping([]), add_columns={"fails": "bigint"})

    said = capsys.readouterr().out
    assert FILE in said
    assert "fails" in said


# --- A change that stops halfway (F8, B14) ----------------------------------------------------


def _refusing(sent: list[str], words: str) -> Callable[[str], None]:
    """An execute that keeps each Hive that worked, and fails the ones holding `words`."""
    def execute(hive: str) -> None:
        if words in hive:
            raise RuntimeError("the warehouse is down")
        sent.append(hive)
    return execute


def _start_the_log(project: Path) -> None:
    _write(project, "admin/log.csv", "when,kind,table,what\n")


def _log_rows(project: Path) -> list[dict[str, str]]:
    with (project / "admin" / "log.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _stopped_at_the_rename(sent: list[str]) -> SavedTable:
    """job_days as the notebook still holds it, once its column was added and its rename
    failed."""
    job_days = _job_days()
    with pytest.raises(RuntimeError, match="the warehouse is down"):
        job_days.change(_refusing(sent, "CHANGE COLUMN"), add_columns={"fails": "bigint"},
                        rename={"events": "event_count"})
    assert any("ADD COLUMNS" in hive for hive in sent)
    return job_days


def test_a_change_stopped_halfway_leaves_the_file_with_what_the_warehouse_holds(
        project: Path) -> None:
    _start_the_log(project)

    _stopped_at_the_rename([])

    hive = _create_hive()
    assert "fails BIGINT" in hive
    assert "events BIGINT" in hive and "event_count" not in hive


def test_of_two_columns_renamed_only_the_one_that_worked_is_in_the_file(project: Path) -> None:
    _start_the_log(project)

    with pytest.raises(RuntimeError, match="the warehouse is down"):
        _job_days().change(_refusing([], "CHANGE COLUMN minutes"),
                           rename={"events": "event_count", "minutes": "run_minutes"})

    hive = _create_hive()
    assert "event_count BIGINT" in hive
    assert "minutes INT" in hive and "run_minutes" not in hive


def test_a_partition_that_fails_leaves_the_column_added_before_it_in_the_file(
        project: Path) -> None:
    _start_the_log(project)
    job_days = _job_days()

    with pytest.raises(RuntimeError, match="the warehouse is down"):
        job_days.change(_refusing([], "PARTITION"), add_columns={"fails": "bigint"},
                        add_partitions=equals(job_days.dt, "2026-09-25"))

    assert "fails BIGINT" in _create_hive()


def test_a_change_stopped_halfway_logs_the_alter_that_worked(project: Path) -> None:
    _start_the_log(project)

    _stopped_at_the_rename([])

    [action] = [row for row in _log_rows(project) if row["what"].startswith("change: ")]
    assert (action["kind"], action["table"]) == ("action", "mart_dev.job_days")
    assert "fails" in action["what"]
    assert "event_count" not in action["what"]


def test_each_alter_is_logged_as_done_before_the_next_is_sent(project: Path) -> None:
    _start_the_log(project)

    _job_days().change(_keeping([]), add_columns={"fails": "bigint"},
                       rename={"events": "event_count"})

    kinds = [row["kind"] for row in _log_rows(project)
             if row["kind"] == "action" or row["what"].startswith("ALTER")]
    assert kinds == ["sent", "action", "sent", "action"]


@pytest.mark.parametrize("restarted", [True, False])
def test_running_a_stopped_change_again_never_adds_the_column_again(
        project: Path, restarted: bool) -> None:
    """In the same notebook, whose job_days was imported before the change, and in a kernel
    restarted since. Refusing the column the table has now is as good as going on."""
    _start_the_log(project)
    job_days = _stopped_at_the_rename([])
    if restarted:
        job_days = _job_days()
    again: list[str] = []

    with contextlib.suppress(ValueError):
        job_days.change(_keeping(again), add_columns={"fails": "bigint"},
                        rename={"events": "event_count"})

    assert not any("ADD COLUMNS" in hive for hive in again)


def test_the_rest_of_a_stopped_change_finishes_it(project: Path) -> None:
    _start_the_log(project)
    _stopped_at_the_rename([])
    rest: list[str] = []

    _job_days().change(_keeping(rest), rename={"events": "event_count"})

    [alter] = [hive for hive in rest if "ALTER TABLE" in hive]
    assert "CHANGE COLUMN events event_count BIGINT" in alter
    hive = _create_hive()
    assert "fails BIGINT" in hive and "event_count BIGINT" in hive


def test_change_given_no_change_is_refused_and_nothing_sent(project: Path) -> None:
    sent: list[str] = []

    with pytest.raises(ValueError, match=r"change\("):
        _job_days().change(_keeping(sent))

    assert sent == []
    assert (project / FILE).read_text(encoding="utf-8") == JOB_DAYS_FILE


# --- remove -----------------------------------------------------------------------------------


def _removed_files(project: Path) -> list[Path]:
    removed = project / "admin" / "removed"
    return sorted(path for path in removed.rglob("*") if path.is_file()) if removed.exists() \
        else []


def test_remove_takes_the_tables_file_out_of_tables(project: Path) -> None:
    _job_days().remove()

    assert not (project / FILE).exists()


def test_remove_keeps_the_tables_file_in_admin_removed(project: Path) -> None:
    _job_days().remove()

    kept = [path for path in _removed_files(project) if path.name.endswith("job_days.py")]
    assert len(kept) == 1
    assert kept[0].read_text(encoding="utf-8") == JOB_DAYS_FILE


def test_remove_keeps_the_tables_exported_hive_in_admin_removed_too(project: Path) -> None:
    job_days = _job_days()
    job_days.export()
    hive_file = project / "tables/mart_dev/job_days.hql"
    exported = hive_file.read_text(encoding="utf-8")

    job_days.remove()

    assert not hive_file.exists()
    kept = [path for path in _removed_files(project) if path.name.endswith("job_days.hql")]
    assert len(kept) == 1
    assert kept[0].read_text(encoding="utf-8") == exported


def test_remove_leaves_the_projects_other_tables_as_they_were(project: Path) -> None:
    _job_days().remove()

    assert (project / "tables/ops/job_events.py").read_text(encoding="utf-8") == JOB_EVENTS_FILE


def test_remove_records_the_lineage_state(project: Path) -> None:
    _job_days().remove()

    rows = _lineage_state_rows(project)
    assert any("remove(" in row["recorded_by"] for row in rows)


def test_remove_says_what_it_moved_and_where(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days()
    capsys.readouterr()

    job_days.remove()

    said = capsys.readouterr().out
    assert FILE in said
    assert "admin/removed/" in said


# --- The table created ------------------------------------------------------------------------


def test_create_sends_the_files_own_create(project: Path) -> None:
    job_days = _job_days()
    sent: list[str] = []

    job_days.create(_keeping(sent))

    assert sent == [to_hive(job_days.logic.create())]
    assert sent[0].startswith("CREATE EXTERNAL TABLE IF NOT EXISTS mart_dev.job_days")


def test_create_is_logged_as_a_send_then_as_an_action(project: Path) -> None:
    _start_the_log(project)
    sent: list[str] = []

    _job_days().create(_keeping(sent))

    send, action = _log_rows(project)
    assert (send["kind"], send["table"], send["what"]) == ("sent", "mart_dev.job_days", sent[0])
    assert (action["kind"], action["table"]) == ("action", "mart_dev.job_days")
    assert action["what"].startswith("create:")


def test_create_records_the_lineage_state(project: Path) -> None:
    _job_days().create(_keeping([]))

    assert any("create(" in row["recorded_by"] for row in _lineage_state_rows(project))


def test_a_create_the_warehouse_refuses_is_not_logged_as_done(project: Path) -> None:
    _start_the_log(project)

    with pytest.raises(RuntimeError, match="the warehouse is down"):
        _job_days().create(_refusing([], "CREATE"))

    assert any("failed" in row["what"] for row in _log_rows(project))
    assert not [row for row in _log_rows(project) if row["what"].startswith("create:")
                and "failed" not in row["what"]]


def test_create_takes_a_prod_table(project: Path) -> None:
    _write(project, "tables/mart_prod/job_days.py",
           JOB_DAYS_FILE.replace("mart_dev", "mart_prod").replace("/dev/", "/prod/"))
    sent: list[str] = []

    Project(project).table("mart_prod.job_days").create(_keeping(sent))

    [hive] = sent
    assert hive.startswith("CREATE EXTERNAL TABLE IF NOT EXISTS mart_prod.job_days")


def test_create_refuses_a_table_of_another_database_and_sends_nothing(project: Path) -> None:
    _write(project, "tables/reports/job_days.py", JOB_DAYS_FILE.replace("mart_dev", "reports"))
    _start_the_log(project)
    sent: list[str] = []

    with pytest.raises(ValueError) as stopped:
        Project(project).table("reports.job_days").create(_keeping(sent))

    message = str(stopped.value)
    assert "reports.job_days" in message and "databases.py" in message
    assert sent == [] and _log_rows(project) == []


def test_create_refuses_a_table_that_isnt_external_and_sends_nothing(project: Path) -> None:
    """The warehouse would keep its files, and drop them with the table."""
    managed = JOB_DAYS_FILE.replace(
        "return create_table(job_days, may_exist=True)",
        'return unchecked_hive("CREATE TABLE mart_dev.job_days (job_id BIGINT)")')
    _write(project, FILE, managed.replace("statement, sum_of,",
                                          "statement, sum_of, unchecked_hive,"))
    _start_the_log(project)
    sent: list[str] = []

    with pytest.raises(ValueError, match="(?i)external"):
        Project(project).table("mart_dev.job_days").create(_keeping(sent))

    assert sent == [] and _log_rows(project) == []


@pytest.mark.parametrize(("location", "database"), [
    ("<LOCATION>", "mart_dev"),
    ("<PROD_LOCATION_ROOT>/mart_prod.db/job_days", "mart_prod"),
])
def test_create_refuses_a_location_left_to_fill_in_and_sends_nothing(
        project: Path, location: str, database: str) -> None:
    text = JOB_DAYS_FILE.replace("/data/team/dev/mart_dev.db/job_days", location)
    _write(project, f"tables/{database}/job_days.py", text.replace("mart_dev", database))
    _start_the_log(project)
    sent: list[str] = []

    with pytest.raises(ValueError) as stopped:
        Project(project).table(f"{database}.job_days").create(_keeping(sent))

    message = str(stopped.value)
    assert location in message and f"tables/{database}/job_days.py" in message
    assert sent == [] and _log_rows(project) == []


# --- What still imports a table to remove (ticket 44, C2) -------------------------------------

BLOCK = "building_blocks/recent_days.py"
RUN = "scheduled_runs/weekly/weekly.ipynb"
IMPORT = "from tables.mart_dev.job_days import job_days\n"


def _write_run(project: Path, *cells: str) -> None:
    """Write the Scheduled run's notebook with these code cells."""
    (project / RUN).parent.mkdir(parents=True)
    notebooks.write_notebook(project / RUN, [("code", cell) for cell in cells])


def _import_it_in(project: Path, relative: str) -> None:
    """Write a file of the Project that imports mart_dev.job_days."""
    if relative.endswith(".ipynb"):
        # A cell Python alone can't read, as a notebook may have, comes first.
        _write_run(project, "%matplotlib inline", f"# scheduled\n{IMPORT}")
    else:
        _write(project, relative, IMPORT)


@pytest.mark.parametrize("relative", [BLOCK, RUN])
def test_remove_refuses_while_a_building_block_or_scheduled_run_imports_the_table(
        project: Path, relative: str) -> None:
    _import_it_in(project, relative)

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert relative in str(refused.value)
    assert (project / FILE).read_text(encoding="utf-8") == JOB_DAYS_FILE
    assert _removed_files(project) == []


def test_remove_names_every_file_that_imports_the_table(project: Path) -> None:
    importing = ["tables/mart_dev/job_totals.py", "tables/mart_dev/job_weeks.py", BLOCK, RUN]
    for relative in importing:
        _import_it_in(project, relative)

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert [each for each in importing if each not in str(refused.value)] == []


@pytest.mark.parametrize("copy", [
    "tables/mart_dev/.ipynb_checkpoints/job_totals-checkpoint.py",
    "building_blocks/.ipynb_checkpoints/recent_days-checkpoint.py",
])
def test_remove_passes_over_the_copy_jupyter_keeps_of_a_file(project: Path, copy: str) -> None:
    _import_it_in(project, copy)

    _job_days().remove()

    assert not (project / FILE).exists()


def _write_in_cp1252(project: Path, code: str) -> None:
    """Write the Building block as an older Windows editor saves it, naming its encoding."""
    path = project / BLOCK
    path.parent.mkdir(parents=True)
    path.write_bytes(f"# -*- coding: cp1252 -*-\n{code}".encode("cp1252"))


def test_remove_reads_a_building_block_in_the_encoding_it_names(project: Path) -> None:
    _write_in_cp1252(project, "OWNERS = ['Zoé']\n")

    _job_days().remove()

    assert not (project / FILE).exists()


def test_remove_names_a_building_block_in_another_encoding_that_imports_the_table(
        project: Path) -> None:
    _write_in_cp1252(project, f"# Les jours de Zoé\n{IMPORT}")

    with pytest.raises(ValueError, match="What happened") as refused:
        _job_days().remove()

    assert BLOCK in str(refused.value)
    assert (project / FILE).is_file()


def test_remove_finds_an_import_over_two_lines_in_a_cell_with_a_magic(project: Path) -> None:
    _write_run(project, "%matplotlib inline\nfrom tables.mart_dev.job_days import (\n"
                        "    job_days,\n)")

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert RUN in str(refused.value)
    assert (project / FILE).is_file()


# A run made before 9 calls project.load with the table's name in place of an import (ADR 0022).
@pytest.mark.parametrize("cell", [
    'run_execute(project.load("mart_dev.job_days").write(), execute)',
    "%time run_execute(project.load('mart_dev.job_days').write(), execute)",
    'for name in ["ops.job_events", "mart_dev.job_days"]:\n'
    "    run_execute(project.load(name).write(), execute)",
], ids=["load", "in_single_quotes_after_a_magic", "a_list_of_names"])
def test_remove_refuses_while_a_run_made_before_9_loads_the_table_by_name(
        project: Path, cell: str) -> None:
    _write_run(project, "from sqlglot_composer import project, run_execute", cell)

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert RUN in str(refused.value)
    assert (project / FILE).is_file()


@pytest.mark.parametrize("relative", [BLOCK, "tables/mart_dev/job_totals.py"])
def test_remove_refuses_while_a_function_of_another_file_loads_the_table_by_name(
        project: Path, relative: str) -> None:
    # The Upgrade leaves a load in a function as it is, so no import names the table.
    _write(project, relative, (
        "from sqlglot_composer import project\n\n\ndef days() -> object:\n"
        '    return project.load("mart_dev.job_days").preview()\n'))

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert f"{relative} loads it by name" in str(refused.value)
    assert (project / FILE).is_file()


@pytest.mark.parametrize("a_run_reads_it", [False, True])
def test_two_tables_that_only_load_each_other_are_removed_one_after_the_other(
        project: Path, a_run_reads_it: bool) -> None:
    other = "tables/mart_dev/job_totals.py"
    for relative, name in ((other, "job_days"), (FILE, "job_totals")):
        text = (project / relative).read_text("utf-8") if relative == FILE else ""
        _write(project, relative, (
            f"{text}\n\ndef theirs() -> object:\n    from sqlglot_composer import project\n"
            f'    return project.load("mart_dev.{name}")\n'))
    if a_run_reads_it:
        _write_run(project, 'project.load("mart_dev.job_totals").theirs()')
        with pytest.raises(ValueError, match="job_totals.py loads it by name"):
            _job_days().remove()
        return

    _job_days().remove()

    assert not (project / FILE).exists()


def test_remove_passes_over_a_file_that_only_speaks_of_the_table(project: Path) -> None:
    _write(project, BLOCK, 'NAME = "mart_dev.job_days"\n')

    _job_days().remove()

    assert not (project / FILE).exists()


def test_remove_passes_over_a_run_that_loads_a_table_of_a_longer_name(project: Path) -> None:
    _write_run(project, "from sqlglot_composer import project",
               'days = project.load("mart_dev.job_days_by_team")')

    _job_days().remove()

    assert not (project / FILE).exists()


def test_remove_with_the_state_locked_never_says_to_export_the_table(
        project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job_days = _job_days()
    # A folder of its name can't be written as a file, whoever runs the test.
    (project / "admin/lineage/lineage_state.csv").mkdir(parents=True)
    capsys.readouterr()

    job_days.remove()

    said = capsys.readouterr().out
    assert not (project / FILE).exists()
    assert NOT_RECORDED in said
    assert "Export the table again" not in said


@pytest.mark.parametrize("call", ["export", "refresh_reference_sheet"])
def test_a_recording_that_fails_stops_no_export_and_no_refresh_and_is_named(
        project: Path, capsys: pytest.CaptureFixture[str], call: str) -> None:
    job_days = _job_days()
    (project / "admin/lineage/lineage_state.csv").mkdir(parents=True)
    capsys.readouterr()

    if call == "export":
        job_days.export()
        said, written = capsys.readouterr().out, "tables/mart_dev/job_days.hql"
    else:
        said = repr(Project(project).refresh_reference_sheet())
        written = "tables/reference_sheet.csv"

    assert (project / written).is_file()
    assert NOT_RECORDED in said


# --- The table's file as it is on disk now (ticket 52) ----------------------------------------


def test_change_finds_a_column_the_user_added_to_the_file_since_the_import(
        project: Path) -> None:
    job_days = _job_days()
    _write(project, FILE, JOB_DAYS_FILE.replace(
        '"dt": "string"', '"fails": "bigint", "dt": "string"'))
    sent: list[str] = []

    job_days.change(sent.append, rename={"fails": "failures"})

    [alter] = [hive for hive in sent if "ALTER TABLE" in hive]
    assert "CHANGE COLUMN fails failures BIGINT" in alter
    assert '"failures": "bigint"' in (project / FILE).read_text(encoding="utf-8")


# --- A file with a byte order mark, or in another encoding (ticket 80) ------------------------


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["unix_lines", "windows_lines"])
@pytest.mark.parametrize(("asked", "before", "after"), [
    ({"add_columns": {"fails": "bigint"}}, '"int", "dt"', '"int", "fails": "bigint", "dt"'),
    ({"rename": {"events": "event_count"}}, '"events": "bigint"', '"event_count": "bigint"'),
    ({"retype": {"minutes": "bigint"}}, '"minutes": "int"', '"minutes": "bigint"'),
], ids=["add_columns", "rename", "retype"])
def test_change_edits_a_file_with_a_byte_order_mark_and_writes_it_without_the_mark(
        project: Path, asked: dict[str, dict[str, str]], before: str, after: str,
        newline: str) -> None:
    text = JOB_DAYS_FILE.replace("\n", newline)
    (project / FILE).write_bytes(text.encode("utf-8"))
    add_byte_order_mark(project / FILE)
    sent: list[str] = []

    _job_days().change(sent.append, **asked)

    assert len([hive for hive in sent if "ALTER TABLE" in hive]) == 1
    assert (project / FILE).read_bytes() == text.replace(before, after).encode("utf-8")


def test_change_leaves_python_the_text_of_a_file_in_the_encoding_it_names(
        project: Path) -> None:
    """Written in UTF-8 under a line that names another, each accent would turn into others."""
    text = f"# -*- coding: cp1252 -*-\n# Les jours de Zoé\n{JOB_DAYS_FILE}"
    (project / FILE).write_bytes(text.encode("cp1252"))

    _job_days().change(_keeping([]), add_columns={"fails": "bigint"})

    with tokenize.open(project / FILE) as file:
        written = file.read()
    assert "# Les jours de Zoé\n" in written
    assert '"fails": "bigint"' in written


def test_change_puts_the_edited_file_in_place_whole(project: Path) -> None:
    """The ALTER has been sent, so a write that stops halfway must leave the old file. A second
    name for the old file still holds it only where it was replaced, and never written over."""
    job_days = _job_days()
    (project / "the_old_file.py").hardlink_to(project / FILE)

    job_days.change(_keeping([]), add_columns={"fails": "bigint"})

    assert '"fails": "bigint"' in (project / FILE).read_text(encoding="utf-8")
    assert (project / "the_old_file.py").read_text(encoding="utf-8") == JOB_DAYS_FILE


# --- A helper .py beside a Scheduled run's notebook (ticket 80) -------------------------------

HELPER = "scheduled_runs/weekly/helper.py"


@pytest.mark.parametrize("code", [
    IMPORT,
    "from tables.mart_dev import job_days\n",
    'from sqlglot_composer import project\n\njob_days = project.load("mart_dev.job_days")\n',
], ids=["import_of_the_file", "import_from_its_folder", "load_by_name"])
def test_remove_refuses_while_a_helper_beside_a_run_uses_the_table(
        project: Path, code: str) -> None:
    _write_run(project, "from helper import *")
    _write(project, HELPER, code)

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert HELPER in str(refused.value)
    assert (project / FILE).is_file()


def test_remove_passes_over_a_helper_python_cant_read_and_names_the_other(
        project: Path) -> None:
    _write(project, HELPER, IMPORT)
    unread = project / "scheduled_runs/weekly/older_helper.py"
    unread.write_bytes(f"# Zoé\n{IMPORT}".encode("cp1252"))  # names no encoding

    with pytest.raises(ValueError) as refused:
        _job_days().remove()

    assert HELPER in str(refused.value)
    assert "older_helper.py" not in str(refused.value)


@pytest.mark.parametrize("line", [IMPORT, 'days = project.load("mart_dev.job_days")'],
                         ids=["import", "load_by_name"])
def test_remove_passes_over_the_notebook_papermill_saved_of_a_past_run(
        project: Path, line: str) -> None:
    """It is a record: no scheduler runs it again."""
    record = project / "scheduled_runs/weekly/runs/2026-09-24.ipynb"
    record.parent.mkdir(parents=True)
    notebooks.write_notebook(record, [("code", line)])
    saved = json.loads(record.read_text(encoding="utf-8"))
    saved["metadata"]["papermill"] = {"version": "2.6"}
    record.write_text(json.dumps(saved), encoding="utf-8")

    _job_days().remove()

    assert not (project / FILE).exists()
