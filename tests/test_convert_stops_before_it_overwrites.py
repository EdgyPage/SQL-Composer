"""Convert stops before it overwrites (Toolbox 8.12, ticket 01): run again over files that hold
something else, convert writes nothing, lists every conflict of the batch at once, and ends with
an OVERWRITE = {...} to paste; answered, it archives each file it writes over to admin/removed/,
leaves each kept one as it is, and never touches a source table's Table reference. The user:
"stop immediately on any overwrite to allow the user to make a decision. I want to keep the
decisions and issues with scripts batched." """

from __future__ import annotations

import ast
import datetime
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import forget_the_projects_modules, toolbox_module, tree_state

import example_database
from sqlglot_composer import project

notebooks = toolbox_module("notebooks")
workflows = toolbox_module("workflows")

NOW = datetime.datetime(2026, 12, 19, 9, 30, 0)
DEV = "mart_dev"
REMOVED = "admin/removed/20261219-093000-fails"

# A staging table, a table it writes, then the Final query, as in test_nothing_left_behind.
FAILS = """\
DROP TABLE IF EXISTS ops_reports.failed_runs;
CREATE TABLE ops_reports.failed_runs AS
SELECT r.run_id, r.job_id, r.dt
FROM ops.job_runs r
WHERE r.dt = '2026-09-24' AND r.status = 'FAILED';
CREATE TABLE IF NOT EXISTS ops_reports.job_fails (job_id BIGINT, fails BIGINT);
INSERT OVERWRITE TABLE ops_reports.job_fails
SELECT f.job_id, COUNT(*) AS fails
FROM ops_reports.failed_runs f
GROUP BY f.job_id;
SELECT j.job_id, j.fails
FROM ops_reports.job_fails j
WHERE j.fails > 0;
"""
# The same, its Final query slightly different: the redo the user wants.
FAILS_AGAIN = FAILS.replace("WHERE j.fails > 0", "WHERE j.fails > 1")

JOB_FAILS = f"{DEV}__job_fails_ops_reports"
FINAL = f"{DEV}__fails"
YOURS = f"tables/{JOB_FAILS}/{JOB_FAILS}.ipynb"
FINAL_NOTEBOOK = f"tables/{FINAL}/{FINAL}.ipynb"
SOURCE_REFERENCE = "references/ops__job_runs.py"
STOPPED = "admin/workflows/convert/fails/stopped.json"


@pytest.fixture
def started(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A started Project, its DEV filled in, its clock stopped, left off Python's path
    afterwards with its modules."""
    monkeypatch.setattr(toolbox_module("unchecked"), "now", lambda: NOW)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.chdir(tmp_path)
    project.start()
    databases = tmp_path / "admin" / "databases.py"
    databases.write_text(databases.read_text(encoding="utf-8")
                         .replace('"<DEV_DATABASE>"', f'"{DEV}"'), encoding="utf-8")
    yield tmp_path
    forget_the_projects_modules()


def convert(root: Path, hive: str, overwrite: object = None, name: str = "fails") -> str:
    """Convert fails.hql, holding `hive`, as the batch `name`: the report."""
    (root / "fails.hql").write_text(hive, encoding="utf-8")
    given = {} if overwrite is None else {"overwrite": overwrite}
    return repr(project.convert(name, files=["fails.hql"], query=example_database.query,
                                database="ops", **given))


def stopped(root: Path, hive: str, overwrite: object = None) -> str:
    """Convert again where it must stop: its refusal, checked to have changed nothing but the
    stop's own record, which check() reads."""
    (root / "fails.hql").write_text(hive, encoding="utf-8")
    before = tree_state(root)
    with pytest.raises(FileExistsError) as refused:
        convert(root, hive, overwrite)
    after = tree_state(root)
    before.pop(STOPPED, None)
    after.pop(STOPPED, None)
    if "admin/workflows/convert/fails" not in before:
        after.pop("admin/workflows/convert/fails", None)
    assert after == before
    return str(refused.value)


def overwrite_block(said: str) -> dict[str, str]:
    """The OVERWRITE = {...} a stop ends with, read as Python reads the names cell."""
    block = said[said.rindex("\nOVERWRITE = {"):]
    return ast.literal_eval(block.split("=", 1)[1].strip())


def converted_then_changed(root: Path) -> None:
    """The batch converted, then one of its files changed by you."""
    convert(root, FAILS)
    notebook = root / YOURS
    notebook.write_text(notebook.read_text(encoding="utf-8").replace("# Try it", "# Mine"),
                        encoding="utf-8")


def test_run_again_over_changed_files_it_writes_nothing_and_lists_every_conflict(
        started: Path) -> None:
    converted_then_changed(started)
    said = stopped(started, FAILS_AGAIN)
    assert "wrote nothing" in " ".join(said.split())
    answers = overwrite_block(said)
    # Yours, changed, and the Final query's files, which the new SQL changes: each listed at
    # once, each proposed "overwrite".
    assert YOURS in answers and FINAL_NOTEBOOK in answers
    assert set(answers.values()) == {"overwrite"}
    # Each line is explicit: the file, that it is replaced, and where the old one goes.
    line = next(each for each in said.splitlines() if f'"{YOURS}"' in each)
    assert "admin/removed/" in line and '"overwrite" replaces it' in line
    assert "changed since" in line
    # A source table's Table reference is never a conflict.
    assert SOURCE_REFERENCE not in said


def test_check_names_a_batch_stopped_on_conflicts_with_the_line_to_answer_them(
        started: Path) -> None:
    converted_then_changed(started)
    said = stopped(started, FAILS_AGAIN)
    checked = repr(project.check())
    assert "fails" in checked and "overwrite=OVERWRITE" in checked
    assert f'"{YOURS}": "overwrite"' in checked
    assert "fresh" not in checked
    convert(started, FAILS_AGAIN, overwrite_block(said))
    assert "overwrite=OVERWRITE" not in repr(project.check())
    assert not (started / STOPPED).exists()


def test_answered_it_archives_each_overwritten_file_and_leaves_each_kept_one(
        started: Path) -> None:
    converted_then_changed(started)
    source = (started / SOURCE_REFERENCE).read_bytes()
    final_before = (started / FINAL_NOTEBOOK).read_text(encoding="utf-8")
    answers = overwrite_block(stopped(started, FAILS_AGAIN))
    answers[YOURS] = "keep"
    report = convert(started, FAILS_AGAIN, answers)
    # Kept: yours, untouched.
    assert "# Mine" in (started / YOURS).read_text(encoding="utf-8")
    assert not (started / REMOVED / YOURS).exists()
    # Overwritten: the new one written, the old one in admin/removed/.
    assert (started / REMOVED / FINAL_NOTEBOOK).read_text(encoding="utf-8") == final_before
    assert (started / FINAL_NOTEBOOK).read_text(encoding="utf-8") != final_before
    assert REMOVED in report and YOURS in report
    assert (started / SOURCE_REFERENCE).read_bytes() == source
    assert not list(started.rglob("fresh"))


def test_it_stops_again_only_on_a_conflict_the_answers_dont_name(started: Path) -> None:
    converted_then_changed(started)
    answers = overwrite_block(stopped(started, FAILS_AGAIN))
    del answers[YOURS]
    said = stopped(started, FAILS_AGAIN, answers)
    assert overwrite_block(said) == {YOURS: "overwrite"}


def test_all_files_answers_every_conflict_at_once(started: Path) -> None:
    converted_then_changed(started)
    statement = started / f"tables/{FINAL}/conversion/statement.hql"
    convert(started, FAILS_AGAIN, {"all_files": "keep"})
    assert "# Mine" in (started / YOURS).read_text(encoding="utf-8")
    assert "j.fails > 1" not in statement.read_text(encoding="utf-8")
    convert(started, FAILS_AGAIN, {"all_files": "overwrite"})
    assert "j.fails > 1" in statement.read_text(encoding="utf-8")
    assert "# Mine" not in (started / YOURS).read_text(encoding="utf-8")
    assert "# Mine" in (started / REMOVED / YOURS).read_text(encoding="utf-8")


def test_the_same_hive_again_is_no_conflict(started: Path) -> None:
    convert(started, FAILS)
    before = tree_state(started)
    convert(started, FAILS)
    assert {path: state for path, state in tree_state(started).items()
            if path.startswith(("tables/", "references/"))} == {
        path: state for path, state in before.items()
        if path.startswith(("tables/", "references/"))}


def test_an_answer_naming_a_file_convert_doesnt_write_is_refused(started: Path) -> None:
    converted_then_changed(started)
    (started / "fails.hql").write_text(FAILS_AGAIN, encoding="utf-8")
    before = tree_state(started)
    with pytest.raises(ValueError, match="tables/no_such/no_such.ipynb") as refused:
        convert(started, FAILS_AGAIN, {"tables/no_such/no_such.ipynb": "overwrite"})
    assert tree_state(started) == before
    assert "writes no such file" in " ".join(str(refused.value).split())


@pytest.mark.parametrize("given", [{YOURS: "replace"}, ["overwrite"]])
def test_an_answer_but_overwrite_or_keep_is_refused(started: Path, given: object) -> None:
    converted_then_changed(started)
    with pytest.raises((TypeError, ValueError), match='"overwrite" or "keep"'):
        convert(started, FAILS_AGAIN, given)


def test_overwrite_true_warns_and_overwrites_every_file(started: Path) -> None:
    converted_then_changed(started)
    with pytest.warns(UserWarning, match=r'overwrite=\{"all_files": "overwrite"\}'):
        convert(started, FAILS_AGAIN, True)
    assert "# Mine" not in (started / YOURS).read_text(encoding="utf-8")
    assert "# Mine" in (started / REMOVED / YOURS).read_text(encoding="utf-8")


# --- A finished batch's name -----------------------------------------------------------------


def finished(root: Path) -> Path:
    """The batch converted, then finished, its folder moved as compare_batch moves it."""
    convert(root, FAILS)
    batches = root / "admin" / "workflows" / "convert"
    (batches / "finished").mkdir()
    (batches / "fails").rename(batches / "finished" / "fails")
    return batches / "finished" / "fails"


def test_a_finished_batchs_name_is_a_conflict_on_its_finished_folder(started: Path) -> None:
    folder = finished(started)
    said = stopped(started, FAILS_AGAIN)
    answers = overwrite_block(said)
    assert answers["admin/workflows/convert/finished/fails/"] == "overwrite"
    line = next(each for each in said.splitlines() if "finished/fails/" in each)
    assert "admin/removed/" in line
    convert(started, FAILS_AGAIN, answers)
    assert not folder.exists()
    assert (started / REMOVED / "admin/workflows/convert/finished/fails/batch.md").is_file()
    assert (started / "admin/workflows/convert/fails/batch.md").is_file()


def test_a_stop_after_the_finished_folder_was_answered_puts_it_back(started: Path) -> None:
    # Answered "overwrite", the folder is moved first; the table files, no batch's record now,
    # still stop the run, which puts everything back, the finished folder too.
    folder = finished(started)
    answered = {"admin/workflows/convert/finished/fails/": "overwrite"}
    said = stopped(started, FAILS_AGAIN, answered)
    assert "finished/fails/" not in said.split("OVERWRITE = {")[-1]
    assert (folder / "batch.md").is_file()


def test_a_finished_folder_kept_is_refused(started: Path) -> None:
    finished(started)
    with pytest.raises(ValueError, match="another name"):
        convert(started, FAILS_AGAIN, {"admin/workflows/convert/finished/fails/": "keep"})


# --- The convert notebook --------------------------------------------------------------------


def test_the_convert_notebooks_names_cell_holds_overwrite_and_step_1_passes_it(
        started: Path) -> None:
    notebook = started / "admin" / "workflows" / "convert" / "convert.ipynb"
    text = "\n".join(cell for _, cell in notebooks.read_cells(notebook))
    names = next(line for line in text.splitlines() if line.startswith("OVERWRITE = {}"))
    assert "stops before writing over" in names
    assert re.search(r"overwrite=OVERWRITE\)", text)


def test_step_1_passes_overwrite_from_the_names_cell(started: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    given: dict[str, object] = {}

    def convert_called(*args: object, **kwargs: object) -> object:
        given.update(kwargs)
        raise RuntimeError("stop here")

    monkeypatch.setattr(project, "convert", convert_called)
    with pytest.raises(RuntimeError, match="stop here"):
        workflows.convert_the_batch({"NAME": "fails", "OVERWRITE": {"all_files": "keep"}},
                                    workflows.Calls(query=example_database.query, execute=None))
    assert given["overwrite"] == {"all_files": "keep"}
