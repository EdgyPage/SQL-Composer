"""convert proposes a Newest-version write (Toolbox 8.11, ticket 03).

Where a write keeps, of its new rows and the rows its table holds, one row for each Key by the
highest of a column, by ROW_NUMBER() ... ORDER BY <column> DESC kept at 1 or by a join to
MAX(<column>), convert proposes "newest_version" for its WRITE, that column for its VERSION,
and the Key with its Partition columns; makes its query the new rows alone; and folds the
staging table the new rows came through, filled again for the next run, and the snapshot
view, a view being offered for folding as a Staging table is. Where nothing keeps one row per
Key, or the rows it keeps them of don't include the table's own, nothing is proposed. The
journeys, one per staging load, are in tests/journeys/test_workflow_journeys.py.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules
from workflow_warehouse import Warehouse

from sqlglot_composer import decisions, project, set_admin_log, to_hive

MAIN = "mart_dev.owner_history_ops_reports"
DAY = "'2026-09-24'"
# The user's staging load, its snapshot view by MAX(version_n), main's write and the fill of
# both again from main, for the next run, as the journeys run it.
LOAD = """INSERT {load} TABLE ops_reports.owner_staging
SELECT c.job_id, c.owner, c.version_n FROM ops_reports.owner_changes c
WHERE c.dt = '2026-09-24';
"""
BY_MAX = LOAD + """DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT u.job_id, MAX(u.version_n) AS version_n FROM (
  SELECT s.job_id, s.version_n FROM ops_reports.owner_staging s
  UNION ALL
  SELECT h.job_id, h.version_n FROM ops_reports.owner_history h WHERE h.dt = '2026-09-24') u
GROUP BY u.job_id;
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt = '2026-09-24')
SELECT u.job_id, u.owner, u.version_n FROM (
  SELECT s.job_id, s.owner, s.version_n FROM ops_reports.owner_staging s
  UNION ALL
  SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
  WHERE h.dt = '2026-09-24') u
JOIN ops_reports.owner_snapshot n ON {on};
INSERT OVERWRITE TABLE ops_reports.owner_staging
SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
DROP VIEW IF EXISTS ops_reports.owner_snapshot;
CREATE VIEW ops_reports.owner_snapshot AS
SELECT h.job_id, MAX(h.version_n) AS version_n FROM ops_reports.owner_history h
GROUP BY h.job_id;
"""
BY_VERSION = "u.job_id = n.job_id AND u.version_n = n.version_n"
OWNER_TABLES = """\
CREATE TABLE ops_reports.owner_changes (job_id BIGINT, owner STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE ops_reports.owner_history (job_id BIGINT, owner STRING, version_n BIGINT)
PARTITIONED BY (dt STRING);
CREATE TABLE ops_reports.owner_staging (job_id BIGINT, owner STRING, version_n BIGINT);
"""
# One row of the day for each job, the new rows and the rows held, with no ranking: no Key
# kept by a column, so nothing is proposed.
STACKED_WITH_ITSELF = """\
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt = '2026-09-24')
SELECT c.job_id, c.owner, c.version_n FROM ops_reports.owner_changes c
WHERE c.dt = '2026-09-24'
UNION ALL
SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
WHERE h.dt = '2026-09-24';
"""
# Each job's newest change of the day, of the changes alone: one row per Key by a column, but
# not of the rows the table holds, so its write replaces the day's Partition.
NEWEST_OF_THE_CHANGES = """\
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.owner, r.version_n FROM (
  SELECT c.job_id, c.owner, c.version_n,
    ROW_NUMBER() OVER (PARTITION BY c.job_id ORDER BY c.version_n {order}) AS rn
  FROM ops_reports.owner_changes c WHERE c.dt = '2026-09-24') r
WHERE r.rn = 1;
"""
# Each job's newest row of the new rows and those held, by ROW_NUMBER: but its lowest, ASC.
OLDEST_OF_BOTH = """\
INSERT OVERWRITE TABLE ops_reports.owner_history PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.owner, r.version_n FROM (
  SELECT u.job_id, u.owner, u.version_n,
    ROW_NUMBER() OVER (PARTITION BY u.job_id ORDER BY u.version_n) AS rn
  FROM (
    SELECT c.job_id, c.owner, c.version_n FROM ops_reports.owner_changes c
    WHERE c.dt = '2026-09-24'
    UNION ALL
    SELECT h.job_id, h.owner, h.version_n FROM ops_reports.owner_history h
    WHERE h.dt = '2026-09-24') u) r
WHERE r.rn = 1;
"""


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its Dev Database filled in."""
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"')
                         .replace('"<DEV_LOCATION_ROOT>"', '"/data/team"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def convert(root: Path, text: str, **given: object) -> str:
    """convert of `text`, the three tables it names described by a stand-in warehouse."""
    warehouse = Warehouse(database="ops")
    warehouse.execute(OWNER_TABLES)
    (root / "owners.hql").write_text(text, encoding="utf-8")
    return repr(project.convert("owners", files=["owners.hql"], query=warehouse.query,
                                database="ops", **given))


def reference(root: Path) -> str:
    return (root / "references" / f"{MAIN.replace('.', '__')}.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("load", ["INTO", "OVERWRITE"])
def test_the_new_rows_alone_are_its_query_and_its_write_keeps_the_newest(started: Path,
                                                                         load: str) -> None:
    report = convert(started, BY_MAX.format(load=load, on=BY_VERSION))
    assert ("Folded ops_reports.owner_snapshot and ops_reports.owner_staging, each a staging "
            "table, a Derived table in the tables that read it") in report
    text = reference(started)
    assert decisions.table_write(text) == decisions.TableWrite.NEWEST_VERSION
    assert decisions.table_version(text) == "version_n"
    assert '    key=["job_id", "dt"],  # proposed' in text
    # Its query, the new rows alone: the staging table's load, folded, with no snapshot, no
    # branch of the rows held and no join to MAX(...), which write() does for it.
    table = project.load(MAIN)
    assert to_hive(table.preview()) == """SELECT
  c.job_id,
  c.owner,
  c.version_n
FROM ops_reports.owner_changes AS c
WHERE
  c.dt = '2026-09-24'"""
    hive = to_hive(table.write())
    assert ("ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY version_n DESC, is_new DESC) AS "
            "version_rank") in hive
    assert f"owner_history_ops_reports.dt = {DAY}" in hive


def test_staging_kept_by_choice_is_read_by_the_newest_version_write(started: Path) -> None:
    report = convert(started, BY_MAX.format(load="OVERWRITE", on=BY_VERSION),
                     staging={"ops_reports.owner_staging": "keep"})
    assert "Folded ops_reports.owner_snapshot, each a staging table" in report
    assert "Kept ops_reports.owner_staging, each a staging table, a Saved table" in report
    assert decisions.table_write(reference(started)) == decisions.TableWrite.NEWEST_VERSION
    assert "FROM mart_dev.owner_staging_ops_reports AS s" in to_hive(
        project.load(MAIN).preview())


@pytest.mark.parametrize("script", [
    BY_MAX.format(load="OVERWRITE", on="u.job_id = n.job_id"),
    STACKED_WITH_ITSELF,
    NEWEST_OF_THE_CHANGES.format(order="DESC"),
    OLDEST_OF_BOTH,
], ids=["a_join_on_the_key_alone", "no_ranking", "the_new_rows_alone", "lowest_kept"])
def test_nothing_is_proposed_where_no_key_keeps_its_newest_of_new_and_held_rows(
        started: Path, script: str) -> None:
    convert(started, script)
    text = reference(started)
    assert decisions.table_write(text) != decisions.TableWrite.NEWEST_VERSION
    assert "VERSION = " not in text
    assert "is_new" not in to_hive(project.load(MAIN).write())


def test_a_create_of_main_at_the_top_pairs_nothing_once_the_view_is_folded(
        started: Path) -> None:
    # Ticket 02 left the snapshot view and main reading each other where the script creates
    # main first: the view read main's copy in dev. Folded into main, the view is a Self-read.
    created = ("CREATE TABLE IF NOT EXISTS ops_reports.owner_history (job_id BIGINT, "
               "owner STRING, version_n BIGINT)\nPARTITIONED BY (dt STRING);\n")
    report = convert(started, created + BY_MAX.format(load="INTO", on=BY_VERSION))
    assert "Skipped" not in report
    assert decisions.table_write(reference(started)) == decisions.TableWrite.NEWEST_VERSION
