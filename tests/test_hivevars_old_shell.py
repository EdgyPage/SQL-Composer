"""A Hivevar answered and exported through 8.x's shell: ticket 28 of toolbox-9-build deletes
this file with the shell. tests/test_hivevars.py holds what a Hivevar does in the Toolbox.
"""

from __future__ import annotations

import datetime
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module

import example_database
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Statement, Table, at_most, export_hive, notebooks,
    project, set_admin_log, hivevar, run_execute, script_tag, statement, to_hive,
)

runs = example_database.job_runs
recent = Table("mart.recent_runs", columns={"run_id": "bigint"},
               location="/data/your_team/mart.db/recent_runs")


# --- Sent ------------------------------------------------------------------------------------


def a_write(answer: object) -> Statement:
    """A write whose WHERE holds dt to a bare Script tag's answer."""
    return statement(INSERT_OVERWRITE(recent), SELECT(runs.run_id), FROM(runs),
                     WHERE(at_most(runs.dt, script_tag(answer))))


# --- Exported --------------------------------------------------------------------------------

def lines_passed(path: Path) -> list[str]:
    """The lines of a .hivevars file a scheduler passes: each but its header's."""
    return [line for line in path.read_text(encoding="utf-8").splitlines()
            if not line.startswith("#")]


def header_of(path: Path) -> str:
    """The header of a .hivevars file, its lines starting # joined into one text."""
    return " ".join(line.removeprefix("# ") for line in
                    path.read_text(encoding="utf-8").splitlines() if line.startswith("#"))


# A Template whose logic gives a create() and a write() holding the Hivevar PERIOD_END.
CREATE_AND_WRITE = '''\
# %%
# logic
from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, WHERE, Table, at_most, create_table, hivevar, script_tag,
    statement,
)
from example_database import job_runs

recent = Table("mart.recent_runs", columns={"run_id": "bigint"},
               location="/data/your_team/mart.db/recent_runs")


def create():
    return create_table(recent, may_exist=True)


def write():
    return statement(INSERT_OVERWRITE(recent), SELECT(job_runs.run_id), FROM(job_runs),
                     WHERE(at_most(job_runs.dt, script_tag(
                         hivevar("PERIOD_END", default="'2026-09-24'")))))
'''


@pytest.fixture
def table_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """mart.recent_runs, a Table folder made from CREATE_AND_WRITE in a started Project, which
    the test works in, as Jupyter runs its notebook; its modules forgotten afterwards."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    (tmp_path / "admin" / "templates" / "hivevar_steps.py").write_text(CREATE_AND_WRITE,
                                                                       encoding="utf-8")
    project.new_table("mart.recent_runs", template="hivevar_steps")
    folder = tmp_path / "tables" / "mart__recent_runs"
    monkeypatch.chdir(folder)
    yield folder
    forget_the_projects_modules()


def test_a_table_notebooks_hivevars_are_passed_with_its_write_steps_only(
        table_folder: Path) -> None:
    # What it wrote, before the Lineage state it records after it (8.8, ticket 03).
    report = repr(export_hive()).split("\nLineage state")[0]
    assert lines_passed(table_folder / "mart__recent_runs.hivevars") == [
        "--hivevar PERIOD_END=2026-09-24"]
    header = header_of(table_folder / "mart__recent_runs.hivevars")
    assert ("mart__recent_runs.hql is never run whole: pass each line below to Hive when your "
            "scheduler runs its write() steps outside the Toolbox, never its create() or "
            "seed(), which a Workflow sends, a seed() once.") in header
    assert "-f mart__recent_runs.hql" not in header
    assert report.endswith("as worked out now, for your scheduler to pass to Hive with its "
                           "write() steps, never its create() or seed().")


# --- A Scheduled run -------------------------------------------------------------------------

@pytest.fixture
def weekly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Project with a Scheduled run, weekly, whose folder the test works in."""
    monkeypatch.setitem(globals(), "START_FROM", "")
    set_admin_log()
    monkeypatch.chdir(tmp_path)
    project.start()
    project.new_scheduled_run("weekly")
    monkeypatch.chdir(tmp_path / "scheduled_runs" / "weekly")
    return tmp_path


def recent_runs() -> dict[str, object]:
    """A run's statements(): one write holding the Hivevar PERIOD_END."""
    return {"recent": a_write(hivevar("PERIOD_END", default="'2026-09-24'"))}


def test_the_build_prints_and_the_run_sends_each_set_line(
        weekly: Path, capsys: pytest.CaptureFixture[str]) -> None:
    built = project.build_run(recent_runs)
    printed = capsys.readouterr().out
    assert ("-- 1 of 1: mart.recent_runs\n"
            "-- Hivevars PERIOD_END: run_execute sends each SET line first, in a call of its "
            "own\nSET hivevar:PERIOD_END=2026-09-24;\n") in printed
    sent: list[str] = []
    built.run(example_database.query, sent.append)
    assert sent[0] == "SET hivevar:PERIOD_END=2026-09-24"
    assert sent[1].endswith("'${hivevar:PERIOD_END}'")


def test_hivevars_gives_one_another_value_by_its_name(
        weekly: Path, capsys: pytest.CaptureFixture[str]) -> None:
    built = project.build_run(recent_runs,
                              hivevars={"PERIOD_END": datetime.date(2026, 10, 31)})
    printed = capsys.readouterr().out
    assert ("Hivevars given by hivevars=, in place of each one's default:\n"
            "  PERIOD_END = datetime.date(2026, 10, 31)\n") in printed
    assert "SET hivevar:PERIOD_END=2026-10-31;" in printed
    sent: list[str] = []
    built.run(example_database.query, sent.append)
    assert sent[0] == "SET hivevar:PERIOD_END=2026-10-31"


@pytest.mark.parametrize("left_empty", [None, ""])
def test_a_parameter_left_empty_sends_the_default(
        weekly: Path, capsys: pytest.CaptureFixture[str], left_empty: object) -> None:
    project.build_run(recent_runs, hivevars={"PERIOD_END": left_empty})
    printed = capsys.readouterr().out
    assert "SET hivevar:PERIOD_END=2026-09-24;" in printed
    assert "so its default is sent" in printed


def test_a_parameters_date_text_is_read_as_that_date(
        weekly: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """hivevars={"PERIOD_END": RUN_DATE} is written before the build reads RUN_DATE, so it
    holds the text the scheduler passed, "2026-10-31": a date, quoted where the tag stood."""
    path = weekly / "scheduled_runs" / "weekly" / "weekly.ipynb"
    notebooks.write_notebook(path, [("code", '# parameters\nimport datetime\n'
                                     'START_FROM: str = ""\n'
                                     "RUN_DATE: datetime.date | None = None")])
    monkeypatch.setitem(globals(), "RUN_DATE", "2026-10-31")
    built = project.build_run(recent_runs, hivevars={"PERIOD_END": globals()["RUN_DATE"]})
    printed = capsys.readouterr().out
    assert '  PERIOD_END = datetime.date(2026, 10, 31), read from "2026-10-31"\n' in printed
    assert "job_runs.dt <= '${hivevar:PERIOD_END}'" in printed
    sent: list[str] = []
    built.run(example_database.query, sent.append)
    assert sent[0] == "SET hivevar:PERIOD_END=2026-10-31"


def test_a_hivevars_value_that_cant_stand_there_is_refused_naming_hivevars(
        weekly: Path) -> None:
    for given in ("last week", ["2026-10-31"]):
        with pytest.raises(TypeError, match="hivevars= gives PERIOD_END .*, which can't stand "
                                            "where its tag stood") as refused:
            project.build_run(recent_runs, hivevars={"PERIOD_END": given})
        assert "In project.build_run(...)'s hivevars=, give PERIOD_END a datetime.date" in str(
            refused.value)


def test_a_hivevars_name_no_statement_uses_is_refused_naming_those_it_does(
        weekly: Path) -> None:
    with pytest.raises(ValueError, match="hivevars= names PERIOD_START, but no Statement of "
                                         "this run has a Hivevar by that name") as refused:
        project.build_run(recent_runs, hivevars={"PERIOD_START": "'2026-10-01'"})
    assert "Its Statements' Hivevars are PERIOD_END." in str(refused.value)


def scheduled_cell_written(folder: Path, defaults: list[str]) -> None:
    """The weekly run's # scheduled cell filled in and saved: a write of its own for each
    default, each holding a Hivevar PERIOD_END of that default."""
    writes = ", ".join(
        f"'recent_{place}': statement(INSERT_OVERWRITE(recent), SELECT(job_runs.run_id), "
        f"FROM(job_runs), WHERE(at_most(job_runs.dt, script_tag(hivevar('PERIOD_END', "
        f"default={default!r})))))" for place, default in enumerate(defaults))
    cell = ("# scheduled\nfrom sqlglot_composer import FROM, INSERT_OVERWRITE, SELECT, WHERE, "
            "Table, at_most, hivevar, script_tag, statement\n"
            "from example_database import job_runs\n"
            "recent = Table('mart.recent_runs', columns={'run_id': 'bigint'}, "
            "location='/data/your_team/mart.db/recent_runs')\n\n"
            f"def statements():\n    return {{{writes}}}\n")
    cells = [(kind, cell if text.startswith("# scheduled") else text)
             for kind, text in notebooks.read_cells(folder / "weekly.ipynb")]
    notebooks.write_notebook(folder / "weekly.ipynb", cells)


def test_the_runs_export_writes_its_hivevars_beside_its_hive(weekly: Path) -> None:
    folder = weekly / "scheduled_runs" / "weekly"
    scheduled_cell_written(folder, ["'2026-09-24'"])
    report = repr(project.export_run_hive("weekly"))
    hql = (folder / "weekly.hql").read_text(encoding="utf-8")
    assert "SET hivevar" not in hql
    assert lines_passed(folder / "weekly.hivevars") == ["--hivevar PERIOD_END=2026-09-24"]
    # The run sends its own SET lines, so its .hivevars, like its .hql, is only to read.
    header = header_of(folder / "weekly.hivevars")
    assert header.startswith('The Hivevars of weekly.hql, beside this file, generated by '
                             'project.export_run_hive("weekly"). The value the run sends for '
                             "each, in a SET hivevar line before each Statement that holds it")
    assert "this file is to read, as weekly.hql is, never to edit or to send" in header
    assert "Pass each line" not in header and "-f weekly.hql" not in header
    assert ("Wrote weekly.hivevars beside it, the value of each Hivevar its Hive holds, "
            "PERIOD_END, as worked out now, which the run sends in its SET hivevar lines: to "
            "read, as the .hql is.") in report


def test_one_name_given_two_values_is_refused_before_any_file_is_written(weekly: Path) -> None:
    folder = weekly / "scheduled_runs" / "weekly"
    scheduled_cell_written(folder, ["'2026-09-24'", "'2026-10-31'"])
    with pytest.raises(ValueError, match="the Hivevar PERIOD_END is worked out as "
                                         "'2026-09-24' for one Statement and '2026-10-31'"):
        project.export_run_hive("weekly")
    assert not (folder / "weekly.hql").exists()


# --- Answered in the decisions cell ----------------------------------------------------------

BARE = ("INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)\n"
        "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
        """WHERE r.dt <= <PARM="PERIOD_END"/> GROUP BY r.job_id, r.dt;\n""")
QUOTED = ("INSERT OVERWRITE TABLE mart.daily_close PARTITION (dt)\n"
          "SELECT r.job_id, COUNT(*) AS runs, r.dt FROM ops.job_runs r\n"
          """WHERE r.dt <= '<PARM="PERIOD_END"/>' GROUP BY r.job_id, r.dt;\n""")
RUN_VALUES = '''import datetime


def period_end() -> datetime.date:
    """The Example database's last day."""
    return datetime.date(2026, 9, 24)
'''
TABLE = "mart_dev.daily_close_mart"
REFERENCE = Path("references") / "mart_dev__daily_close_mart.py"


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in, holding building_blocks/run_values.py."""
    monkeypatch.setattr(sys, "path", [str(tmp_path), *sys.path])
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', '"mart_dev"'), encoding="utf-8")
    (tmp_path / "building_blocks" / "run_values.py").write_text(RUN_VALUES, encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()
    sys.modules.pop("building_blocks.run_values", None)


def converted(root: Path, script: str) -> None:
    """The script converted, as the batch closing, into mart_dev.daily_close_mart."""
    (root / "close.hql").write_text(script, encoding="utf-8")
    project.convert("closing", files=["close.hql"], query=example_database.query,
                    database="ops")


def test_a_tag_answered_hivevar_is_written_into_its_reference(started: Path) -> None:
    converted(started, BARE)
    said = repr(project.write_decisions({TABLE: {
        "location": "/data/team/mart_dev.db/daily_close", "kind": "history", "seed": {},
        "tags": {"PERIOD_END": hivevar("PERIOD_END", default="'2026-09-24'")}}}))
    assert f"Each Decision of {TABLE} is made." in said
    assert ("tags: PERIOD_END is the Hivevar PERIOD_END: the Toolbox sends "
            "SET hivevar:PERIOD_END=<value> before each Statement that holds it") in said
    reference = REFERENCE.read_text(encoding="utf-8")
    assert "from sqlglot_composer import hivevar  # for a Hivevar in TAGS" in reference
    assert ('    "PERIOD_END": hivevar("PERIOD_END", default="\'2026-09-24\'"),  #'
            in reference)
    assert "r.dt <= '${hivevar:PERIOD_END}'" in to_hive(project.load(TABLE).write())


def test_a_quoted_tag_answered_hivevar_with_a_run_value_imports_both(started: Path) -> None:
    from building_blocks.run_values import period_end as users_period_end

    converted(started, QUOTED)
    project.write_decisions({TABLE: {
        "location": "/data/team/mart_dev.db/daily_close",
        "tags": {"PERIOD_END": hivevar("PERIOD_END", default=users_period_end)}}})
    reference = REFERENCE.read_text(encoding="utf-8")
    assert "from building_blocks.run_values import period_end  # a Run value" in reference
    assert "from sqlglot_composer import hivevar  # for a Hivevar in TAGS" in reference
    assert '    "PERIOD_END": hivevar("PERIOD_END", default=period_end),  #' in reference
    write = project.load(TABLE).write()
    assert "r.dt <= '${hivevar:PERIOD_END}'" in to_hive(write)
    sent: list[str] = []
    run_execute(write, sent.append)
    assert sent[0] == "SET hivevar:PERIOD_END=2026-09-24"


def test_answered_again_with_text_drops_the_hivevar_import(started: Path) -> None:
    converted(started, BARE)
    project.write_decisions({TABLE: {
        "location": "/data/team/mart_dev.db/daily_close",
        "tags": {"PERIOD_END": hivevar("PERIOD_END", default="'2026-09-24'")}}})
    project.write_decisions({TABLE: {"tags": {"PERIOD_END": "'2026-09-23'"}}})
    reference = REFERENCE.read_text(encoding="utf-8")
    assert "import hivevar" not in reference
    assert "r.dt <= '2026-09-23'" in to_hive(project.load(TABLE).write())


def test_a_hivevar_whose_default_cant_stand_there_is_left_unwritten(started: Path) -> None:
    converted(started, QUOTED)
    said = repr(project.write_decisions({TABLE: {"tags": {
        "PERIOD_END": hivevar("PERIOD_END", default="'2026-09-24'")}}}))
    assert "tags: PERIOD_END stands inside quotes already, so its answer has none" in said
    assert "hivevar" not in REFERENCE.read_text(encoding="utf-8")


def test_the_convert_notebooks_decisions_cell_is_read_with_its_hivevar(started: Path) -> None:
    """The Workflow's run cells read DECISIONS without running the cell: hivevar(...), its
    default an imported Run value, is read as the Hivevar the cell would make."""
    workflows = toolbox_module("workflows")
    path = workflows.notebook_path(started, workflows.CONVERT)
    cell = ("from sqlglot_composer import hivevar\n"
            "from building_blocks.run_values import period_end\n"
            'DECISIONS = {"mart_dev.daily_close_mart": {"tags": {'
            '"PERIOD_END": hivevar("PERIOD_END", default=period_end)}}}\n')
    cells = [(kind, cell if text.startswith("DECISIONS =") else text)
             for kind, text in notebooks.read_cells(path)]
    notebooks.write_notebook(path, cells)
    read = workflows.given_inputs(started, workflows.CONVERT)
    answer = read["DECISIONS"]["mart_dev.daily_close_mart"]["tags"]["PERIOD_END"]
    assert repr(answer) == 'hivevar("PERIOD_END", default=period_end)'
