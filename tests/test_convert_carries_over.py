"""What you recorded in a table's file, carried into the one convert writes in its place (the
review of toolbox-9-build tickets 59 to 70): what still applies is there, and the rest
is said.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import test_convert as hive_conversion

from sqlglot_composer import Project, onboarding
from sqlglot_composer.core.describe import StandIn
from sqlglot_composer.saved_tables import Table

# A Project started on disk, the test in its admin/, with the Dev Database mart_dev.
project = hive_conversion.project
SLOW = "tables/mart_dev/slow.py"
NEWEST = """CREATE TABLE IF NOT EXISTS ops.latest (job_id BIGINT, minutes INT, seen STRING);
INSERT OVERWRITE TABLE ops.latest
SELECT job_id, minutes, seen FROM (
  SELECT job_id, minutes, seen, ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY seen DESC) AS n
  FROM (SELECT job_id, minutes, seen FROM ops.latest
        UNION ALL SELECT job_id, minutes, seen FROM ops.job_events) u) r
WHERE n = 1;"""


@pytest.fixture
def warehouse() -> StandIn:
    return StandIn(Table("ops.job_events", columns={
        "job_id": "bigint", "minutes": "int", "seen": "string"}))


def convert_again(project: Path, hive: str, warehouse: StandIn, capsys: pytest.CaptureFixture,
                  changes: dict[str, str], name: str = "slow", end: str = ""
                  ) -> tuple[str, str]:
    """Convert, change the table's file as you would, and convert over it: its text then, and
    what convert printed."""
    onboarding.convert(name, hive, query=warehouse)
    [path] = (project / "tables/mart_dev").glob("*.py")
    text = path.read_text(encoding="utf-8")
    for old, new in changes.items():
        assert text.count(old) == 1, text
        text = text.replace(old, new)
    path.write_text(text + end, encoding="utf-8")
    capsys.readouterr()
    relative = path.relative_to(project).as_posix()
    beside = [relative.replace(".py", ending) for ending in (".hql", ".original.hql")]
    onboarding.convert(name, hive, query=warehouse,
                       overwrite=dict.fromkeys([relative, *beside], "overwrite"))
    return path.read_text(encoding="utf-8"), capsys.readouterr().out


def test_a_file_you_recorded_nothing_in_is_made_again_with_no_word(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    _, printed = convert_again(project, "SELECT job_id FROM ops.job_events", warehouse, capsys,
                               {})
    assert "carried over" not in printed and "the file before" not in printed


def test_a_file_in_another_encoding_is_carried_over_from_as_any_other(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    hive = "SELECT job_id, minutes FROM ops.job_events"
    onboarding.convert("slow", hive, query=warehouse)
    path = project / SLOW
    text = path.read_text(encoding="utf-8").replace('"minutes": "int"', '"minutes": "bigint"')
    path.write_bytes(f"# -*- coding: cp1252 -*-\n{text}\n# Ask Zo\u00e9.\n".encode("cp1252"))
    capsys.readouterr()

    onboarding.convert("slow", hive, query=warehouse, overwrite=dict.fromkeys(
        [SLOW, *(SLOW.replace(".py", end) for end in (".hql", ".original.hql"))], "overwrite"))

    assert "job_id" in path.read_text(encoding="utf-8")


def test_the_logic_an_upgrade_kept_is_the_same_however_its_set_lines_are_written(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    settings = "SET hivevar:low=10;\nSET hivevar:least=${hivevar:low};\n"
    query = "SELECT job_id FROM ops.job_events WHERE minutes > ${hivevar:least};"
    onboarding.convert("slow", settings + query, query=warehouse)
    # The Hive an 8.x convert kept, which an Upgrade to 9 moved here.
    kept = (project / "admin/removed/20261201-080000-upgrade_9.0/tables/mart_dev__slow"
            / "conversion/in_dev.hql")
    kept.parent.mkdir(parents=True)
    kept.write_text("set  hivevar:low =  10 -- the day's least\n;\n"
                    "SET hivevar:least=${low};\nSET hive.exec.parallel;\n"
                    f"INSERT OVERWRITE TABLE mart_dev.slow {query}", encoding="utf-8")
    capsys.readouterr()

    onboarding.convert(
        "slow", settings + query.replace(">", "<"), query=warehouse, overwrite=dict.fromkeys(
            [SLOW, SLOW.replace(".py", ".hql"), SLOW.replace(".py", ".original.hql")],
            "overwrite"))

    assert "< ${hivevar:least}" in (project / SLOW).with_suffix(".hql").read_text("utf-8")
    assert "the logic of the file before" not in capsys.readouterr().out


def test_the_name_you_gave_a_column_is_carried_and_what_reads_it_too(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    hive = "SELECT job_id, SUM(minutes) FROM ops.job_events GROUP BY job_id"
    text, printed = convert_again(
        project, hive, warehouse, capsys, {
            "COLUMN_1_NAME = None": 'COLUMN_1_NAME = "total"',
            "    stored_as=": '    does_not_add_up=["total"],\n    stored_as='})
    assert 'COLUMN_1_NAME = "total"' in text and "does_not_add_up=[COLUMN_1_NAME or" in text
    assert 'COLUMN_1_NAME = "total"; does_not_add_up=' in printed
    assert "not carried over" not in printed
    exported = (project / SLOW).with_suffix(".hql").read_text(encoding="utf-8")
    assert "AS total" in exported


def test_a_name_given_to_another_calculation_is_not_carried(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    hive = "SELECT job_id, SUM(minutes) FROM ops.job_events GROUP BY job_id"
    text, printed = convert_again(project, hive, warehouse, capsys, {
        "COLUMN_1_NAME = None  # Decision: Name the column for":
            'COLUMN_1_NAME = "total"  # of'})
    assert "COLUMN_1_NAME = None" in text
    assert 'not carried over: COLUMN_1_NAME = "total"' in printed


def test_a_script_tags_answer_is_carried_and_code_of_yours_is_said(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    hive = ('SELECT job_id FROM ops.job_events WHERE seen = <PARM="DAY"/> AND minutes > '
            '<PARM="MOST"/>')
    text, printed = convert_again(project, hive, warehouse, capsys, {
        "\nDAY = None": "\nDAY = \"'2026-09-24'\"",
        "\nMOST = None": "\ndef most() -> int:\n    return 5\n\n\nMOST = run_value(most)"})
    assert "DAY = \"'2026-09-24'\"" in text and "MOST = None" in text
    assert "MOST = run_value(most), as it calls code of the file before" in printed
    assert "= '2026-09-24'" in (project / SLOW).with_suffix(".hql").read_text(encoding="utf-8")


def test_write_is_carried_only_where_it_is_what_write_does(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    """The new write() keeps the newest row of each Key, whatever you called the old one."""
    text, printed = convert_again(project, NEWEST, warehouse, capsys, {
        "WRITE = None": 'WRITE = "new_rows"',
        "    stored_as=": '    key=["job_id"],\n    stored_as='}, name="latest")
    assert "WRITE = None" in text and 'key=["job_id"],' in text
    assert 'WRITE = "new_rows", as the new write() asks for WRITE = "newest_version"' in printed


def test_a_file_that_isnt_python_is_replaced_and_said(
        project: Path, warehouse: StandIn, capsys: pytest.CaptureFixture) -> None:
    text, printed = convert_again(project, "SELECT job_id FROM ops.job_events", warehouse,
                                  capsys, {}, end="\nkey = [\n")
    assert "couldn't be read: it isn't Python" in printed
    assert "admin/removed/" in printed
    assert Project(project).table("mart_dev.slow")._columns == {"job_id": "bigint"}
    assert "key = [" not in text
