"""The Newest-version write's Decisions (Toolbox 8.11, ticket 03): "write": "newest_version"
and "version".

A History table's write may keep, for each Key and Partition, only the row with the highest
Version column. Answered in the decisions cell as "write": "newest_version" with "version"
beside it, the answer writes a VERSION line after the table's WRITE and rewrites its write() to
INSERT_OVERWRITE(..., newest_version=<table>.<version>); answered alone, "version" changes the
column; another write answered later takes the VERSION line out. It is refused for a table with
no Key, with no Version column, for a column the table lacks or whose type Hive can't order, for
a table whose write isn't one, and for a Rebuilt table, which has no write.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules

import example_database
from sqlglot_composer import decisions, project, set_admin_log, to_hive
from sqlglot_composer.notebooks import logic_cell

TABLE = "mart_dev.t_mart"
# Each job's runs of a day: convert proposes its write, replace_partition, and its Key from its
# query, job_runs' run_id. Kept as each job's latest run, it is a Newest-version write, its Key
# the job, its Version column the run's id.
RUNS_OF_A_DAY = """INSERT OVERWRITE TABLE mart.t PARTITION (dt = '2026-09-24')
SELECT r.job_id, r.status, r.run_id FROM ops.job_runs r WHERE r.dt = '2026-09-24';
"""
NEWEST_RUN = {TABLE: {"write": "newest_version", "version": "run_id",
                      "key": ["job_id", "dt"]}}


@pytest.fixture
def converted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project whose Dev Database places each table, with RUNS_OF_A_DAY converted."""
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"')
                         .replace('"<DEV_LOCATION_ROOT>"', '"/data/team"'), encoding="utf-8")
    (tmp_path / "t.hql").write_text(RUNS_OF_A_DAY, encoding="utf-8")
    project.convert("t", files=["t.hql"], query=example_database.query, database="ops")
    yield tmp_path
    forget_the_projects_modules()


def _reference(root: Path) -> str:
    return (root / "references" / "mart_dev__t_mart.py").read_text(encoding="utf-8")


def _logic(root: Path) -> str:
    return logic_cell(root / "tables" / "mart_dev__t_mart" / "mart_dev__t_mart.ipynb")


def _refused(answers: dict[str, dict[str, object]]) -> str:
    with pytest.raises(ValueError, match="wrote nothing") as refused:
        project.write_decisions(answers)
    return str(refused.value)


def test_answering_a_newest_version_write_writes_its_version_line_and_its_write(
        converted: Path) -> None:
    report = repr(project.write_decisions(NEWEST_RUN))
    text = _reference(converted)
    assert ('WRITE = "newest_version"  # answered, in place of the proposed '
            "replace_partition: its INSERT OVERWRITE replaces each Partition it writes, "
            "keeping the others") in text
    assert ("# The Version column of its Newest-version write: for each Key, each write keeps "
            'only the\n# row where this column is highest. To use another column, answer '
            '"version" in the\n# decisions cell.\nVERSION = "run_id"  # answered, nothing '
            "proposed: named in the decisions cell\n") in text
    assert decisions.table_write(text) == decisions.TableWrite.NEWEST_VERSION
    assert decisions.table_version(text) == "run_id"
    call = ('INSERT_OVERWRITE(t_mart, partition={"dt": "2026-09-24"}, '
            "newest_version=t_mart.run_id)")
    assert f"return statement({call}, *rows())" in _logic(converted)
    assert (f"mart_dev.t_mart: write: wrote {call} into write() in "
            "tables/mart_dev__t_mart/mart_dev__t_mart.ipynb.") in report
    still_open = {each.kind for each in decisions.open_decisions(text, TABLE)}
    assert not still_open & {decisions.TABLE_WRITE, decisions.TABLE_VERSION, decisions.KEY}
    # Its write builds, keeping each job's highest run_id of the day.
    hive = to_hive(project.load(TABLE).write())
    assert ("ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY run_id DESC, is_new DESC)"
            in hive)


def test_a_version_answered_alone_changes_the_column_and_text_is_warned_of(
        converted: Path) -> None:
    project.write_decisions(NEWEST_RUN)
    report = repr(project.write_decisions({TABLE: {"version": "status"}}))
    text = _reference(converted)
    assert ('VERSION = "status"  # answered, nothing proposed: named in the decisions cell'
            in text)
    assert "newest_version=t_mart.status)" in _logic(converted)
    assert ("mart_dev.t_mart: version: status is a string, so the highest version is the last "
            "in alphabetical order, not the biggest number: '10' comes before '9'.") in report


def test_another_write_answered_later_takes_the_version_line_out(converted: Path) -> None:
    project.write_decisions(NEWEST_RUN)
    # ops.job_runs has no Table reference here, so no Key of its rows is seen: with none of
    # its own, the table's every row is saved.
    project.write_decisions({TABLE: {"write": "append", "key": None}})
    text = _reference(converted)
    assert "VERSION = " not in text and "The Version column" not in text
    assert ('return statement(INSERT_INTO(t_mart, partition={"dt": "2026-09-24"}), *rows())'
            in _logic(converted))


def test_a_newest_version_write_with_no_key_or_no_version_column_is_refused(
        converted: Path) -> None:
    said = _refused({TABLE: {"write": "newest_version", "key": None}})
    assert ('mart_dev.t_mart: write: "newest_version" keeps, for each Key, the row with the '
            "highest Version column, and mart_dev.t_mart has no Key") in said
    assert ('mart_dev.t_mart: write: "newest_version" keeps, for each Key, the row with the '
            'highest Version column, and none is named: answer "version" beside it') in said
    assert "VERSION = " not in _reference(converted)  # nothing written


@pytest.mark.parametrize(("version", "said"), [
    ("run", "mart_dev.t_mart: version: 'run' is no column of mart_dev.t_mart; did you mean "
     "run_id?"),
    ("proposed", "mart_dev.t_mart: version: nothing was proposed for mart_dev.t_mart, so there "
     "is nothing to accept"),
], ids=["no column", "nothing proposed"])
def test_a_version_that_names_no_column_is_refused(converted: Path, version: str,
                                                   said: str) -> None:
    assert said in _refused({TABLE: {**NEWEST_RUN[TABLE], "version": version}})


def test_a_version_column_hive_cant_order_is_refused_naming_its_type(converted: Path) -> None:
    path = converted / "references" / "mart_dev__t_mart.py"
    typed = _reference(converted).replace('"run_id": "bigint"', '"run_id": "array<int>"')
    path.write_text(typed, encoding="utf-8")
    assert ("mart_dev.t_mart: version: run_id's type is array<int>, which Hive can't order"
            in _refused(NEWEST_RUN))


def test_a_version_for_a_write_that_isnt_newest_version_is_refused(converted: Path) -> None:
    assert ("mart_dev.t_mart: version: only a Newest-version write has a Version column, and "
            "mart_dev.t_mart's write isn't one" in _refused({TABLE: {"version": "run_id"}}))


def test_a_newest_version_write_under_all_tables_is_refused(converted: Path) -> None:
    with pytest.raises(ValueError, match="wrote nothing") as refused:
        project.write_decisions({"all_tables": {"write": "newest_version"}}, [TABLE])
    said = str(refused.value)
    assert 'all_tables: write: "newest_version" is answered for each table on its own' in said


def test_a_rebuilt_table_has_no_newest_version_write(converted: Path) -> None:
    said = _refused({TABLE: {**NEWEST_RUN[TABLE], "kind": "rebuilt"}})
    assert "mart_dev.t_mart: write: mart_dev.t_mart is a Rebuilt table" in said
    # Nor a Version column: its own refusal says so, not that its write isn't one.
    said = _refused({TABLE: {"kind": "rebuilt", "version": "run_id"}})
    assert "mart_dev.t_mart: version: mart_dev.t_mart is a Rebuilt table" in said


def test_a_partition_column_is_no_version_column(converted: Path) -> None:
    assert ("mart_dev.t_mart: version: dt is a partition column of mart_dev.t_mart, one value "
            "in each Partition" in _refused({TABLE: {**NEWEST_RUN[TABLE], "version": "dt"}}))


def test_an_open_version_line_waits_while_the_write_is_newest_version() -> None:
    text = "\n".join([
        '"""t."""', "", "x = 1", "",
        'WRITE = "newest_version"  # proposed newest_version: its write keeps the newest row',
        "",
        *decisions.version_block(None, "nothing in its write names one"),
    ])
    (decision,) = decisions.open_decisions(text, TABLE)
    assert decision.question() == (
        "version: the Version column of its Newest-version write, nothing proposed, as nothing "
        "in its write names one: answer the column whose highest value marks the newest "
        'version of a row with the same Key, such as "version_n"')
    # Under a write that is no Newest-version write, an open VERSION line waits on nothing.
    other = text.replace('WRITE = "newest_version"  # proposed newest_version',
                         'WRITE = "append"  # proposed append')
    assert decisions.open_decisions(other, TABLE) == []
    # check() prints it to paste, to fill in.
    assert ('        "version": "<FILL IN>",  # the column whose highest value marks a row\'s '
            "newest version: nothing proposed, as nothing in its write names one"
            in decisions.paste_lines([decision]))
