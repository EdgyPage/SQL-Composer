"""A table written, read, then written again in one script (Toolbox 8.11, ticket 02).

A state-based script loads a staging table, builds a snapshot view from it and the main table,
overwrites main's Partition from staging, the snapshot and main, then fills staging and the
snapshot again from main, for the next run. Convert keeps, as each table's logic, the write
its readers in the script saw, and notes each later write in batch.md and the table's
checklist as the state the next run reads, so staging and main no longer read each other. A
table no one reads between its writes keeps the rule before: a later INSERT OVERWRITE replaces
the writes before it. Across scripts nothing changes: two tables that each read the other are
refused.

Main reading itself waits on ticket 01 (a Self-read is never a loop) before run_tables takes
it, so these journeys stop at what convert writes.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from conftest import forget_the_projects_modules, toolbox_module, tree_state

import example_database
from sqlglot_composer import Table, project, set_admin_log, to_hive
from sqlglot_composer.core.describe import StandIn

DEV = "mart_dev"
STAGING = "mart_dev.owner_staging_ops_reports"
SNAPSHOT = "mart_dev.owner_snapshot_ops_reports"
MAIN = "mart_dev.owner_history_ops_reports"

# The user's shape (map Q13), its staging load an INSERT INTO or an INSERT OVERWRITE.
STATE_BASED = """\
INSERT {load} TABLE ops_reports.owner_staging
SELECT o.job_id, o.owner, 1 AS version_n, o.dt FROM ops.job_owners o
WHERE o.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT s.job_id, MAX(s.version_n) AS version_n FROM ops_reports.owner_staging s
GROUP BY s.job_id
UNION ALL
SELECT h.job_id, MAX(h.version_n) AS version_n FROM ops_reports.owner_history h
GROUP BY h.job_id;
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt='2026-09-24')
SELECT s.job_id, s.owner, s.version_n FROM ops_reports.owner_staging s
JOIN ops_reports.owner_snapshot n ON s.job_id = n.job_id
UNION ALL
SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
INSERT OVERWRITE TABLE ops_reports.owner_staging
SELECT h.job_id, h.owner, h.version_n, h.dt FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT h.job_id, MAX(h.version_n) AS version_n FROM ops_reports.owner_history h
GROUP BY h.job_id;
"""

# The three tables as the warehouse holds them at work, which DESCRIBE answers for.
ORIGINALS = StandIn(
    Table("ops_reports.owner_history",
          columns={"job_id": "bigint", "owner": "string", "version_n": "bigint",
                   "dt": "string"}, partitioned_by=["dt"],
          location="/data/ops_reports.db/owner_history"),
    Table("ops_reports.owner_staging",
          columns={"job_id": "bigint", "owner": "string", "version_n": "bigint",
                   "dt": "string"}, location="/data/ops_reports.db/owner_staging"),
    Table("ops_reports.owner_snapshot", columns={"job_id": "bigint", "version_n": "bigint"},
          location="/data/ops_reports.db/owner_snapshot"),
    partitions={"ops_reports.owner_history": ["dt=2026-09-23", "dt=2026-09-24"]})


def warehouse(hive: str) -> pd.DataFrame:
    """The user's query at work, standing in: the Example database, beside the three tables of
    the state-based script, which it answers DESCRIBE and SHOW PARTITIONS of."""
    words = hive.split()
    if words and words[-1].lower().startswith("ops_reports.") and words[0].upper() in (
            "DESCRIBE", "SHOW"):
        return ORIGINALS(hive)
    return example_database.query(hive)


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its Dev Database filled in."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', f'"{DEV}"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


# Since ticket 03 a view a statement after it reads is offered for folding, and the snapshot,
# which its script DROPs, is proposed folded: kept, as these tests hold each table's logic.
KEEP_THE_SNAPSHOT = {"ops_reports.owner_snapshot": "keep"}


def convert(root: Path, text: str, name: str = "state", **given: object) -> str:
    (root / f"{name}.hql").write_text(text, encoding="utf-8")
    return repr(project.convert(name, files=[f"{name}.hql"], query=warehouse,
                                database="ops", **given))


def batch_md(root: Path, name: str = "state") -> str:
    path = root / "admin" / "workflows" / "convert" / name / "batch.md"
    return path.read_text(encoding="utf-8")


def checklist(root: Path, table: str) -> str:
    stem = table.replace(".", "__")
    return (root / "tables" / stem / "conversion" / "checklist.md").read_text(encoding="utf-8")


def reference(root: Path, table: str) -> str:
    stem = table.replace(".", "__")
    return (root / "references" / f"{stem}.py").read_text(encoding="utf-8")


def reads(table: str) -> set[str]:
    """The tables a converted table's query reads, by name, itself among them if it does."""
    tables_read_by = toolbox_module("running").tables_read_by
    return {each._name for each in tables_read_by(project.load(table).preview())}


def statement_line(index: str, line: int) -> str:
    """batch.md's line for the statement at `line` of state.hql."""
    return next(each for each in index.splitlines() if f"state.hql line {line}," in each)


# --- The user's shape, both staging loads ----------------------------------------------------


@pytest.mark.parametrize(("load", "kind"), [
    ("INTO", '"history"  # TODO: proposed history: its INSERT INTO adds rows to the ones it'),
    ("OVERWRITE", '"rebuilt"  # TODO: proposed rebuilt: its INSERT OVERWRITE names no '),
], ids=["insert_into", "insert_overwrite"])
def test_a_state_based_script_keeps_the_write_its_readers_saw(started: Path, load: str,
                                                              kind: str) -> None:
    report = convert(started, STATE_BASED.format(load=load), staging=KEEP_THE_SNAPSHOT)
    assert "Skipped" not in report
    assert f"into 3 Saved tables in {DEV}" in report
    # Staging's logic is its load, never its fill from main, so the two don't read each other.
    assert reads(STAGING) == {"ops.job_owners"}
    # The snapshot reads staging's copy in dev, and main as it was before this run wrote it.
    assert reads(SNAPSHOT) == {STAGING, "ops_reports.owner_history"}
    # Main reads staging, the snapshot and itself (a Self-read, ticket 01).
    assert reads(MAIN) == {STAGING, SNAPSHOT, MAIN}
    # Its Decisions are proposed from its load, not from the fill after it.
    assert f'KIND = {kind}' in reference(started, STAGING)


def test_each_later_write_is_a_note_in_batch_md_with_its_hive(started: Path) -> None:
    convert(started, STATE_BASED.format(load="INTO"), staging=KEEP_THE_SNAPSHOT)
    index = batch_md(started)
    assert statement_line(index, 1).endswith(f"{STAGING}, written by its notebook")
    assert statement_line(index, 5).endswith(
        f"{SNAPSHOT}, written by its notebook (was a view)")
    assert statement_line(index, 17).endswith(
        f"the state the next run reads, left out of {STAGING}' logic, as the tables that read "
        "it saw the write before it; a note on its checklist. This write's Hive: "
        f"`INSERT OVERWRITE TABLE {STAGING} SELECT h.job_id, h.owner, h.version_n, h.dt "
        f"FROM {MAIN} AS h WHERE h.dt = '2026-09-24'`")
    assert statement_line(index, 21).endswith(
        f"the state the next run reads, left out of {SNAPSHOT}' logic, as the tables that "
        "read it saw the write before it; a note on its checklist. This write's Hive: "
        f"`CREATE VIEW {SNAPSHOT} AS SELECT h.job_id, MAX(h.version_n) AS version_n "
        f"FROM {MAIN} AS h GROUP BY h.job_id`")


def test_each_later_write_is_a_note_in_its_tables_checklist(started: Path) -> None:
    convert(started, STATE_BASED.format(load="OVERWRITE"), staging=KEEP_THE_SNAPSHOT)
    notes = checklist(started, STAGING).split("## Notes", 1)[1]
    assert (
        "- The state the next run reads: state.hql line 17 writes this table again after "
        "the tables that read it. That write isn't part of its logic, which is the write "
        "those tables saw, and nothing runs it for you: each run writes this table from its "
        "logic alone. The original, your warehouse's table, holds what that later write left, "
        "so a compare with it shows differences you should expect. That write's Hive: "
        f"`INSERT OVERWRITE TABLE {STAGING} SELECT h.job_id, h.owner, h.version_n, h.dt "
        f"FROM {MAIN} AS h WHERE h.dt = '2026-09-24'`") in notes
    assert "The state the next run reads" not in checklist(started, MAIN)


def test_only_the_tables_read_as_they_were_get_a_table_reference_from_describe(
        started: Path) -> None:
    # The source, and main, which the snapshot reads before this run writes it; never staging
    # or the snapshot, whose later writes read nothing as it was.
    report = convert(started, STATE_BASED.format(load="INTO"), staging=KEEP_THE_SNAPSHOT)
    assert ("Added Table references, from DESCRIBE: references/ops__job_owners.py and "
            "references/ops_reports__owner_history.py.") in report


def test_insert_intos_before_the_read_stack_and_the_write_after_it_is_a_note(
        started: Path) -> None:
    convert(started,
            "INSERT INTO TABLE ops_reports.events SELECT r.job_id, 'run' AS kind\n"
            "  FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n"
            "INSERT INTO TABLE ops_reports.events SELECT a.run_id, 'alert' AS kind\n"
            "  FROM ops.run_alerts a WHERE a.dt = '2026-09-24';\n"
            "CREATE TABLE ops_reports.counted AS SELECT e.kind, COUNT(*) AS n\n"
            "  FROM ops_reports.events e GROUP BY e.kind;\n"
            "INSERT OVERWRITE TABLE ops_reports.events SELECT r.job_id, 'run' AS kind\n"
            "  FROM ops.job_runs r WHERE r.dt = '2026-09-23';\n")
    events = to_hive_of("mart_dev.events_ops_reports")
    assert "UNION ALL" in events and "2026-09-23" not in events
    index = batch_md(started)
    assert "stacked into mart_dev.events_ops_reports's write after the one before it" in index
    assert statement_line(index, 7).split("`: ", 1)[1].startswith(
        "the state the next run reads, left out of mart_dev.events_ops_reports' logic")


def test_a_tables_read_of_itself_splits_nothing(started: Path) -> None:
    # Its first write reads itself, a Self-read, not a reader of its rows: the last
    # INSERT OVERWRITE still replaces it.
    convert(started,
            "INSERT OVERWRITE TABLE ops_reports.grows SELECT r.job_id FROM ops.job_runs r\n"
            "  WHERE r.dt = '2026-09-24'\n"
            "  AND r.job_id NOT IN (SELECT g.job_id FROM ops_reports.grows g);\n"
            "INSERT OVERWRITE TABLE ops_reports.grows SELECT r.job_id FROM ops.job_runs r\n"
            "  WHERE r.dt = '2026-09-23';\n")
    assert "2026-09-23" in to_hive_of("mart_dev.grows_ops_reports")
    index = batch_md(started)
    assert ("nothing: a later INSERT OVERWRITE of mart_dev.grows_ops_reports replaces it"
            in index)
    assert "the state the next run reads" not in index


# --- A table no one reads between its writes keeps the rule before ---------------------------


def test_a_table_written_twice_with_no_read_between_keeps_its_last_overwrite(
        started: Path) -> None:
    # The read of ops.jobs between the two writes reads another table, not this one.
    convert(started,
            "INSERT OVERWRITE TABLE ops_reports.last SELECT r.job_id\n"
            "  FROM ops.job_runs r WHERE r.dt = '2026-09-23';\n"
            "CREATE TABLE ops_reports.names AS SELECT j.job_id, j.job_name FROM ops.jobs j;\n"
            "INSERT OVERWRITE TABLE ops_reports.last SELECT r.job_id\n"
            "  FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n")
    logic = to_hive_of("mart_dev.last_ops_reports")
    assert "2026-09-24" in logic and "2026-09-23" not in logic
    index = batch_md(started)
    assert ("nothing: a later INSERT OVERWRITE of mart_dev.last_ops_reports replaces it"
            in index)
    assert "the state the next run reads" not in index


def test_a_read_before_the_first_write_reads_the_table_as_it_was_and_splits_nothing(
        started: Path) -> None:
    convert(started,
            "CREATE TABLE ops_reports.before AS SELECT j.job_id FROM ops.jobs j;\n"
            "INSERT OVERWRITE TABLE ops.jobs SELECT j.job_id, j.job_name, j.team, j.region\n"
            "  FROM ops.jobs j WHERE j.team = 'data';\n"
            "INSERT OVERWRITE TABLE ops.jobs SELECT j.job_id, j.job_name, j.team, j.region\n"
            "  FROM ops.jobs j WHERE j.team = 'web';\n")
    assert "'web'" in to_hive_of("mart_dev.jobs_ops")
    assert "the state the next run reads" not in batch_md(started)


def to_hive_of(table: str) -> str:
    return to_hive(project.load(table).preview())


# --- Across scripts nothing changes ----------------------------------------------------------


def test_two_tables_each_reading_the_other_across_scripts_are_refused(started: Path) -> None:
    (started / "x.hql").write_text(
        "INSERT OVERWRITE TABLE ops_reports.x SELECT y.job_id FROM ops_reports.y y;\n",
        encoding="utf-8")
    (started / "y.hql").write_text(
        "INSERT OVERWRITE TABLE ops_reports.y SELECT x.job_id FROM ops_reports.x x;\n",
        encoding="utf-8")
    before = tree_state(started)
    with pytest.raises(ValueError, match=r"ops_reports\.x and ops_reports\.y each read the "
                       r"other, so neither can be written first"):
        project.convert("loop", files=["x.hql", "y.hql"], query=warehouse)
    assert tree_state(started) == before


def test_a_read_in_another_script_splits_nothing(started: Path) -> None:
    # The reader in other.hql runs after both writes in first.hql, so it saw the last.
    (started / "first.hql").write_text(
        "INSERT OVERWRITE TABLE ops_reports.last SELECT r.job_id\n"
        "  FROM ops.job_runs r WHERE r.dt = '2026-09-23';\n"
        "INSERT OVERWRITE TABLE ops_reports.last SELECT r.job_id\n"
        "  FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n", encoding="utf-8")
    (started / "other.hql").write_text(
        "INSERT OVERWRITE TABLE ops_reports.copy SELECT l.job_id FROM ops_reports.last l;\n",
        encoding="utf-8")
    project.convert("two", files=["other.hql", "first.hql"], query=warehouse)
    assert "2026-09-24" in to_hive_of("mart_dev.last_ops_reports")
    assert "the state the next run reads" not in batch_md(started, "two")
