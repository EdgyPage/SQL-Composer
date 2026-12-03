"""How a History table's write adds its rows (Toolbox 8.10, ticket 12): its "write" Decision.

Each History table convert and new_table write has a WRITE line in its Table reference beside
its KIND: "append", which adds every row the write gives; "replace_partition", which replaces
each Partition its rows land in; or "new_rows", a New-rows write, adding only the rows the table
doesn't hold yet. It is proposed from the write, accepted as 8.5's proposals are, answered again
to change it, and the answer writes the Table notebook's write() to match. A Rebuilt table has
none, as it has no Seed.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules

import example_database
from sqlglot_composer import converting, decisions, project, set_admin_log
from sqlglot_composer.notebooks import logic_cell

SELECTED = "SELECT r.job_id, r.status FROM ops.job_runs r"
# A script that writes a table, then ends in its Final query (ticket 11), which reads ops alone.
FINAL = f"INSERT INTO TABLE mart.other\n{SELECTED} WHERE r.dt = '2026-09-24';\n{SELECTED}"
# Each write a script may make of mart.t, and the write proposed for it, with why; None where
# no WRITE line is written, as for a table proposed Rebuilt.
WRITES = {
    "insert into": (
        f"INSERT INTO TABLE mart.t\n{SELECTED} WHERE r.dt = '2026-09-24';\n",
        "append", "its INSERT INTO adds every row it gives"),
    "overwrite of one partition": (
        "INSERT OVERWRITE TABLE mart.t PARTITION (dt = '2026-09-24')\n"
        f"{SELECTED} WHERE r.dt = '2026-09-24';\n",
        "replace_partition", "its INSERT OVERWRITE replaces each Partition it writes, keeping "
        "the others"),
    "dynamic overwrite": (
        "INSERT OVERWRITE TABLE mart.t PARTITION (dt)\n"
        "SELECT r.job_id, r.status, r.dt FROM ops.job_runs r WHERE r.dt = '2026-09-24';\n",
        "replace_partition", "its INSERT OVERWRITE replaces each Partition it writes, keeping "
        "the others"),
    "overwrite with no partition": (
        f"INSERT OVERWRITE TABLE mart.t\n{SELECTED} WHERE r.dt = '2026-09-24';\n",
        None, ""),
}


@pytest.fixture
def placed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A Project whose Dev and Prod Databases place each table under their location_root."""
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    project.add_references("ops.job_runs", query=example_database.query)
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"')
                         .replace('"<DEV_LOCATION_ROOT>"', '"/data/team"')
                         .replace('"<PROD_DATABASE>"', '"team_prod"')
                         .replace('"<PROD_LOCATION_ROOT>"', '"/data/team_prod"'),
                         encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def _converted(root: Path, script: str, dev: str = "t_mart") -> str:
    """The Table reference convert writes for the one table it makes of `script`, a batch
    named t, its copy in dev mart_dev.<dev>."""
    (root / "t.hql").write_text(script, encoding="utf-8")
    project.convert("t", files=["t.hql"], query=example_database.query, database="ops")
    return (root / "references" / f"mart_dev__{dev}.py").read_text(encoding="utf-8")


def _write_lines(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.startswith("WRITE = ")]


def _logic(root: Path, dev: str = "t_mart") -> str:
    stem = f"mart_dev__{dev}"
    return logic_cell(root / "tables" / stem / f"{stem}.ipynb")


@pytest.mark.parametrize("write", list(WRITES))
def test_each_write_proposes_how_it_adds_its_rows_saying_why(placed: Path, write: str) -> None:
    script, proposed, why = WRITES[write]
    lines = _write_lines(_converted(placed, script))
    said = repr(project.check())
    if proposed is None:
        assert lines == []  # a Rebuilt table has no write to decide
        assert "write: " not in said
        return
    # Made and marked # proposed, as its write() does it already: it waits on nothing, and
    # check() names it among the lines proposed, which an answer may still change.
    line = f'WRITE = "{proposed}"  # proposed {proposed}: {why}'
    assert lines == [line]
    assert line in said
    assert "write: how each write" not in said and '"write": "<FILL IN>"' not in said


def test_a_final_query_is_proposed_a_history_table_with_a_new_rows_write() -> None:
    # A script's Final query, its last query after a statement that writes a table (ticket
    # 11), is proposed History, with a New-rows write.
    statements = converting.batch_statements([("t.hql", f"{FINAL};\n")], "ops", "mart.t")
    final = statements[-1]
    assert converting.is_final_query(final) and final.table == "mart.t"
    why = "a Final query's rows are stored outside the script, as a table that grows"
    assert converting.proposed_table_kind(statements, "mart.t", "ops") == (
        decisions.TableKind.HISTORY, why)
    assert converting.proposed_table_write(statements, "mart.t", "ops") == (
        decisions.TableWrite.NEW_ROWS, why)
    # A query alone, which is no Final query, is still a Rebuilt table, with no write.
    (alone,) = converting.batch_statements([("t.hql", f"{SELECTED};\n")], "ops", "mart.t")
    assert not converting.is_final_query(alone)
    assert converting.proposed_table_kind([alone], "mart.t", "ops")[0] == "rebuilt"
    assert converting.proposed_table_write([alone], "mart.t", "ops") == (None, "")


def test_a_new_rows_write_is_read_back_from_its_hive() -> None:
    hive = """INSERT INTO mart.t PARTITION(dt)
SELECT new_rows.* FROM (SELECT DISTINCT r.job_id, r.dt FROM ops.job_runs AS r) AS new_rows
LEFT JOIN (SELECT DISTINCT job_id, dt, TRUE AS held FROM mart.t) AS t
  ON new_rows.dt = t.dt AND (new_rows.job_id IS NULL) = (t.job_id IS NULL)
  AND COALESCE(new_rows.job_id, 0) = COALESCE(t.job_id, 0)
WHERE t.held IS NULL"""
    assert converting.proposed_write_of_hive(hive, "mart.t") == (
        decisions.TableWrite.NEW_ROWS, "its INSERT INTO adds only the rows it doesn't hold yet")
    assert converting.proposed_write_of_hive(
        "INSERT INTO mart.t SELECT r.job_id FROM ops.job_runs AS r", "mart.t") == (
        decisions.TableWrite.APPEND, "its INSERT INTO adds every row it gives")


def test_accepting_new_rows_writes_it_into_write_and_answering_again_changes_it_back(
        placed: Path) -> None:
    _converted(placed, WRITES["insert into"][0])
    reference = placed / "references" / "mart_dev__t_mart.py"
    assert "return statement(INSERT_INTO(t_mart), *rows())" in _logic(placed)
    report = repr(project.write_decisions({"mart_dev.t_mart": {"write": "new_rows"}}))
    text = reference.read_text(encoding="utf-8")
    assert ('WRITE = "new_rows"  # answered, in place of the proposed append: its INSERT '
            "INTO adds every row it gives") in text
    assert decisions.table_write(text) == decisions.TableWrite.NEW_ROWS
    assert "return statement(INSERT_INTO(t_mart, only_new_rows=True), *rows())" in (
        _logic(placed))
    assert ("mart_dev.t_mart: write: wrote INSERT_INTO(t_mart, only_new_rows=True) into "
            "write() in tables/mart_dev__t_mart/mart_dev__t_mart.ipynb") in report
    assert "write" not in [each.kind for each in
                           decisions.open_decisions(text, "mart_dev.t_mart")]
    project.write_decisions({"mart_dev.t_mart": {"write": "proposed"}})
    assert decisions.table_write(reference.read_text(encoding="utf-8")) == "append"
    assert "return statement(INSERT_INTO(t_mart), *rows())" in _logic(placed)


def test_replace_partition_writes_insert_overwrite_into_write(placed: Path) -> None:
    _converted(placed, WRITES["dynamic overwrite"][0])
    project.write_decisions({"mart_dev.t_mart": {"write": "new_rows"}})
    logic = _logic(placed)
    assert "INSERT_INTO(t_mart, only_new_rows=True)" in logic
    assert "from sqlglot_composer import INSERT_INTO" in logic
    project.write_decisions({"mart_dev.t_mart": {"write": "replace_partition"}})
    assert "return statement(INSERT_OVERWRITE(t_mart), *rows())" in _logic(placed)


def test_a_named_partition_is_kept_as_the_answer_rewrites_the_write(placed: Path) -> None:
    _converted(placed, WRITES["overwrite of one partition"][0])
    project.write_decisions({"mart_dev.t_mart": {"write": "new_rows"}})
    assert ('INSERT_INTO(t_mart, partition={"dt": "2026-09-24"}, only_new_rows=True)'
            in _logic(placed))
    assert project.load("mart_dev.t_mart").write() is not None


@pytest.mark.parametrize("given, said", [
    ("daily", "mart_dev.t_mart: write: 'daily' is no write of a History table: answer "
     '"append", "replace_partition", "new_rows" or "newest_version", or "proposed"'),
    ("replace_partition", "mart_dev.t_mart: write: mart_dev.t_mart has no Partition to "
     'replace: answer "append" or "new_rows"'),
], ids=["no write", "no partition"])
def test_a_write_that_cant_be_written_is_refused(placed: Path, given: str, said: str) -> None:
    _converted(placed, WRITES["insert into"][0])
    with pytest.raises(ValueError, match="wrote nothing") as refused:
        project.write_decisions({"mart_dev.t_mart": {"write": given}})
    assert said in str(refused.value)


def test_a_rebuilt_table_has_no_write_to_answer(placed: Path) -> None:
    _converted(placed, WRITES["overwrite with no partition"][0])
    with pytest.raises(ValueError, match="mart_dev.t_mart: write: mart_dev.t_mart is a Rebuilt "
                       "table, which each write replaces whole"):
        project.write_decisions({"mart_dev.t_mart": {"write": "append"}})
    # Answered History in the same cell, it has a write to answer.
    project.write_decisions({"mart_dev.t_mart": {"kind": "history", "write": "new_rows"}})
    text = (placed / "references" / "mart_dev__t_mart.py").read_text(encoding="utf-8")
    assert decisions.table_write(text) == decisions.TableWrite.NEW_ROWS
    # Answered Rebuilt again, its WRITE line goes, as its SEED does.
    project.write_decisions({"mart_dev.t_mart": {"kind": "rebuilt"}})
    assert _write_lines((placed / "references" / "mart_dev__t_mart.py")
                        .read_text(encoding="utf-8")) == []


def test_a_table_with_no_write_line_has_no_write_to_answer(placed: Path) -> None:
    with pytest.raises(ValueError, match="ops.job_runs: write: ops.job_runs has no write to "
                       "decide"):
        project.write_decisions({"ops.job_runs": {"write": "append"}})


def test_all_tables_accepts_each_tables_proposed_write_and_offers_an_open_one_once(
        placed: Path) -> None:
    for name in ("a", "b"):
        (placed / f"{name}.hql").write_text(
            WRITES["overwrite with no partition"][0].replace("mart.t", f"mart.{name}"),
            encoding="utf-8")
    project.convert("ab", files=["a.hql", "b.hql"], query=example_database.query,
                    database="ops")
    project.write_decisions({"all_tables": {"kind": "history"}},
                            ["mart_dev.a_mart", "mart_dev.b_mart"])
    said = repr(project.check())
    assert said.count('"write": "<FILL IN>"') == 1
    assert ('    "all_tables": {' in said
            and '        "write": "<FILL IN>",  # "append", "replace_partition" or "new_rows"'
            in said)
    report = repr(project.write_decisions({"all_tables": {"write": "append"}},
                                          ["mart_dev.a_mart", "mart_dev.b_mart"]))
    assert ("all_tables: write \"append\": written into mart_dev.a_mart and mart_dev.b_mart."
            in report)
    for name in ("a", "b"):
        text = (placed / "references" / f"mart_dev__{name}_mart.py").read_text(encoding="utf-8")
        assert decisions.table_write(text) == decisions.TableWrite.APPEND


def test_a_final_querys_table_is_proposed_history_new_rows_and_every_column_its_key(
        placed: Path) -> None:
    why = "a Final query's rows are stored outside the script, as a table that grows"
    # Its query makes no Key of its own: job_runs' Key, run_id, isn't among its columns. A
    # Final query of a batch of one script is named for the batch: mart_dev.t.
    text = _converted(placed, f"{FINAL} WHERE r.dt = '2026-09-24';\n", "t")
    assert f'KIND = "history"  # TODO: proposed history: {why}' in text
    assert _write_lines(text) == [f'WRITE = "new_rows"  # proposed new_rows: {why}']
    assert 'key=["job_id", "status"],  # proposed' in text
    # Its write() is the New-rows write proposed, from the start, as its WRITE is made.
    assert "return statement(INSERT_INTO(t, only_new_rows=True), *rows())" in (
        _logic(placed, "t"))
    # Its rows can repeat, so "append" with its Key is refused (ticket 20); with no Key, each
    # row it gives is saved.
    with pytest.raises(ValueError, match='"append" saves every row its Final query gives'):
        project.write_decisions({"mart_dev.t": {"kind": "proposed", "write": "append"}})
    project.write_decisions({"mart_dev.t": {"kind": "proposed", "write": "append",
                                            "key": None}})
    assert "return statement(INSERT_INTO(t), *rows())" in _logic(placed, "t")


def test_promote_refuses_a_history_table_whose_write_is_open(placed: Path) -> None:
    # An INSERT OVERWRITE of the whole table is proposed Rebuilt; answered History, nothing
    # says how its write adds rows, so its write is open until answered.
    _converted(placed, WRITES["overwrite with no partition"][0])
    project.write_decisions({"mart_dev.t_mart": {"kind": "history", "key": None}})
    project.write_decisions({"mart_dev.t_mart": {"seed": {}}})
    with pytest.raises(ValueError, match=r"(?s)mart_dev.t_mart: .*has a Decision open, write: "
                       "how each write adds its rows"):
        project.promote("mart_dev.t_mart")
    project.write_decisions({"mart_dev.t_mart": {"write": "append"}})
    text = (placed / "references" / "mart_dev__t_mart.py").read_text(encoding="utf-8")
    assert not decisions.open_decisions(text, "mart_dev.t_mart")
