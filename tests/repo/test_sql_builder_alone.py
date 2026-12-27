"""SQL Builder's folder works on its own (toolbox-9-build ticket 65; ADR 0021).

`sqlglot_composer/sql_builder/` is part of the Toolbox, and a person may copy it alone, as
`sql_builder/`, into a repo where the rest of the Toolbox isn't. So these hold that:

- copied into an empty place, a new Python that can't see the Toolbox draws a query with it and
  converts a workbook, and the Hive is the Toolbox's, byte for byte;
- nothing in it imports a file outside it, or a library but sqlglot and ipywidgets, asks a
  warehouse for anything, or changes a table;
- no refusal in it names a call only the Toolbox has;
- it holds its own README.md, requirements.txt, LICENSE and version.txt, each true, and checks
  itself as it is imported.
"""

from __future__ import annotations

import ast
import datetime
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

import builder_notebook
import export_clean
import sqlglot_composer
import toolbox_registry
from builder_notebook import run_work
from conftest import without_the_newer_note
from sqlglot_composer.sql_builder import checks, files
from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.sql_builder.workbooks.reader import read_workbook
from test_sql_builder import DRAWN

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / toolbox_registry.FOLDER / toolbox_registry.SQL_BUILDER
FILES = sorted(FOLDER.rglob("*.py"))
VERSION = sqlglot_composer.TOOLBOX_VERSION
WORKBOOK = ROOT / "copilot" / "examples" / "01_formulas.xlsx"
# A Python that finds neither the Toolbox nor what the folder doesn't ask for.
UNSEEN = "import sys; sys.modules.update(sqlglot_composer=None, pandas=None, numpy=None)\n"


def copy_the_helper(at: Path) -> None:
    """Put the tests' own helper, which presses the controls, in `at`, reading SQLBuilder from
    the folder copied there."""
    helper = Path(builder_notebook.__file__).read_text(encoding="utf-8")
    helper = helper.replace("sqlglot_composer.sql_builder", "sql_builder").replace(
        "from sqlglot_composer import SQLBuilder", "from sql_builder import SQLBuilder")
    (at / "builder_notebook.py").write_text(helper, encoding="utf-8")


def copy_alone(at: Path, name: str = "sql_builder") -> Path:
    """Copy the folder alone into `at`, an empty place, as `name`."""
    shutil.copytree(FOLDER, at / name, ignore=shutil.ignore_patterns("__pycache__"))
    return at / name


def printed_alone(at: Path, code: str) -> str:
    """What `code` prints in a new Python started in `at`, which can't see the Toolbox."""
    done = export_clean.fresh_python(at, UNSEEN + code)
    assert done.returncode == 0, done.stderr
    return without_the_newer_note(done.stdout).rstrip("\n")


# --- On its own, in a new Python --------------------------------------------------------------

# One drawing: a Filter, a New column and a Join of two pasted tables.
DRAWING, _ = DRAWN["a table named as SQL Builder names its own"]


def test_the_folder_alone_draws_a_query_as_the_toolbox_does(tmp_path: Path) -> None:
    copy_alone(tmp_path)
    copy_the_helper(tmp_path)
    drawn = printed_alone(tmp_path, (
        "from builder_notebook import Work, run_work\n"
        f"shown = run_work({DRAWING!r})\n"
        "print(shown.copied[0])\n"))
    assert drawn == run_work(DRAWING).copied[0].rstrip("\n")
    assert "WHERE" in drawn and "LEFT JOIN" in drawn


# Two queries after WITH, one of them joined.
PASTED = """WITH day_runs AS (
  SELECT job_id, COUNT(*) AS runs FROM ops.job_runs GROUP BY job_id
),
day_teams AS (SELECT job_id, team FROM ops.jobs WHERE team <> 'none')
SELECT day_runs.job_id, day_runs.runs, day_teams.team
FROM day_runs
JOIN day_teams ON day_runs.job_id = day_teams.job_id"""


def test_the_folder_alone_draws_pasted_sql_of_two_ctes(tmp_path: Path) -> None:
    copy_alone(tmp_path)
    lines, checked, sql = printed_alone(tmp_path, (
        "from sql_builder.drawing import Drawing\n"
        "from sql_builder.hive_reader import read_drawing\n"
        "from sql_builder.hive_taken import drawing_of, take\n"
        f"read = read_drawing({PASTED!r}, {{}}, 'result')\n"
        "drawing = Drawing()\n"
        "take(drawing, drawing_of(read, drawing))\n"
        "print([(line.name, line.start) for line in drawing.lines])\n"
        "print(read.is_proven)\n"
        "print(drawing.sql_to_save())\n")).split("\n", 2)
    drawn = ast.literal_eval(lines)
    assert "day_teams" in [name for name, _ in drawn] and len(drawn) == 2
    assert checked == "True"
    assert "FROM ops.job_runs" in sql and "FROM ops.jobs" in sql


def test_the_folder_alone_converts_a_workbook_as_the_toolbox_does(tmp_path: Path) -> None:
    copy_alone(tmp_path)
    shutil.copy(WORKBOOK, tmp_path / "book.xlsx")
    converted = printed_alone(tmp_path, (
        "from pathlib import Path\n"
        "from sql_builder.workbooks.hive import hive_texts, workbook_hive\n"
        "from sql_builder.workbooks.reader import read_workbook\n"
        "print(hive_texts(workbook_hive(read_workbook(Path('book.xlsx')))))\n"))
    texts = hive_texts(workbook_hive(read_workbook(WORKBOOK)))
    assert texts
    assert ast.literal_eval(converted) == texts


def test_both_imports_give_sql_builder(tmp_path: Path) -> None:
    from sqlglot_composer import SQLBuilder

    assert SQLBuilder.__module__ == "sqlglot_composer.sql_builder.controls"
    copy_alone(tmp_path)
    assert printed_alone(tmp_path, (
        "from sql_builder import *\n"
        "import sql_builder\n"
        "print(sorted(sql_builder.__all__), SQLBuilder(), sql_builder.VERSION)")) == (
            "['SQLBuilder', 'VERSION'] <SQL Builder: a notebook shows its controls here> "
            f"SQL Builder {VERSION}")


def test_the_folder_works_inside_a_package_of_yours(tmp_path: Path) -> None:
    (tmp_path / "ours").mkdir()
    (tmp_path / "ours" / "__init__.py").write_text("", encoding="utf-8")
    copy_alone(tmp_path / "ours")
    code = "from ours.sql_builder import SQLBuilder; print('here')"
    assert printed_alone(tmp_path, code) == "here"


# --- What it can't do, as it isn't there ------------------------------------------------------


def test_nothing_in_the_folder_imports_a_file_outside_it() -> None:
    assert [bad for bad in toolbox_registry.imports_outside(FOLDER.parent)
            if bad.startswith("sql_builder/")] == []


def test_an_import_out_of_the_folder_is_refused(tmp_path: Path) -> None:
    core = tmp_path / "sql_builder" / "core"
    core.mkdir(parents=True)
    (tmp_path / "sql_builder" / "steps.py").write_text(
        "from . import drawing\nfrom .core.shared import counted\nfrom ..running import x\n"
        "from .. import project\nimport pandas\n", encoding="utf-8")
    (core / "shared.py").write_text(
        "from .. import checks\nfrom ..html_page import page\n"
        "from ...core.tables import Table\nimport sqlglot_composer\n", encoding="utf-8")
    assert sorted(toolbox_registry.imports_outside(tmp_path)) == [
        "sql_builder/core/shared.py imports ...core.tables",
        "sql_builder/core/shared.py imports sqlglot_composer",
        "sql_builder/steps.py imports ..project",
        "sql_builder/steps.py imports ..running",
        "sql_builder/steps.py imports pandas"]


# What asks a warehouse for something, by the name a call of it has.
WAREHOUSE_CALLS = {"execute", "executemany", "query", "run_query", "run_execute", "connect",
                   "cursor", "read_sql", "to_sql", "submit"}
# sqlglot's own executor, which runs a SELECT over rows held in Python, on this computer.
ON_THIS_COMPUTER = ["sql_builder/core/writing.py: sqlglot.executor.execute"]


def called(path: Path) -> Iterator[str]:
    """Each call in a file, as it is written, such as sqlglot.executor.execute."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            yield ast.unparse(node.func)


def test_nothing_in_the_folder_sends_a_statement() -> None:
    sending = [f"{path.relative_to(FOLDER.parent).as_posix()}: {call}"
               for path in FILES for call in called(path)
               if call.split(".")[-1] in WAREHOUSE_CALLS]
    assert sending == ON_THIS_COMPUTER


# sqlglot's names for the statements that write, change or drop a table. core/writing.py spells
# the whole Toolbox's Statements as text, and core/engine.py checks that sqlglot spells them
# right; nothing in the folder sends one, as the test above holds.
CHANGES_A_TABLE = {"Insert", "Create", "Drop", "Alter", "Delete", "Update", "Merge", "Command",
                   "TruncateTable", "LoadData"}
SPELLS_THEM = {"sql_builder/core/writing.py", "sql_builder/core/engine.py"}


def test_nothing_that_answers_sql_builder_makes_a_write_or_a_drop() -> None:
    """Reading one, as isinstance(statement, exp.Insert) does, is no making."""
    making = {path.relative_to(FOLDER.parent).as_posix(): call
              for path in FILES for call in called(path)
              if call.startswith("exp.") and call.split(".")[1] in CHANGES_A_TABLE}
    assert set(making) == SPELLS_THEM


def texts_in(path: Path) -> list[str]:
    """Each text in a file's code, an f-string's pieces included, its docstrings left out."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    alone = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and id(node) not in alone]


def test_no_text_in_the_folder_names_a_call_only_the_toolbox_has() -> None:
    names = sorted(set(sqlglot_composer.__all__) - {"SQLBuilder", "TOOLBOX_VERSION", "VERSION"})
    call = re.compile(rf"\b(?:{'|'.join(names)})\(")
    naming = [f"{path.name}: {text}" for path in FILES for text in texts_in(path)
              if call.search(text)]
    assert naming == []


# Each thing a person may do there that has much to say, its words printed after each.
A_LONG_SESSION = """
from pathlib import Path
from builder_notebook import *

builder = new_builder({"runs": "Run ID,mins\\n1,12", "teams": "run_id,team\\n1,data"})


def look():
    print(words_of(builder.whole))


look()
for kind in ("new_column", "join", "filter"):
    put_in(builder, len(builder.drawing.shapes), LABELS[kind])
    look()
for number in (2, 1):
    choose_shape(builder, number)
    take_shape_out(builder)
choose_shape(builder, 0)
for formula in ("ROUNDX([@mins])", "mins*2", "[@minz]*2", "VLOOKUP([@mins],runs,9,FALSE)",
                "EOMONTH([@mins],1)", "LET(a,1,a)", "[@mins]*2"):
    set_to(builder, "Its formula", formula)
    look()
    press(builder, "Save all")
    look()
for button in ("Save SQL", "Save as text", "Save as Excel"):
    press(builder, button)
    look()
set_to(builder, "The database they are in", "my db")
press(builder, "Save SQL")
look()
set_to(builder, "The database they are in", "")
press(builder, "Add a line")
put_in(builder, 0, LABELS["filter"])
set_to(builder, "Condition 1: value", "1")
set_to(builder, "The table you save is called", "Keys")
look()
set_to(builder, "The table you save is called", "kept")
for button in ("Save all", "Save as Excel"):
    press(builder, button)
    look()
for book in sorted(Path("books").glob("*.xlsx")):
    for upload in ("Open a saved Excel file", "Open SQL or a workbook"):
        give_file(builder, upload, book.name, book.read_bytes())
        look()
print(SQLBuilder.__doc__)
"""


def test_alone_only_one_sentence_names_the_toolbox(tmp_path: Path) -> None:
    """A person there has no Toolbox, no Project and no onboarding to go to."""
    copy_alone(tmp_path)
    copy_the_helper(tmp_path)
    (tmp_path / "books").mkdir()
    for book in [WORKBOOK, *(ROOT / "tests" / "fixtures" / "workbook_text").glob("*.xlsx")]:
        shutil.copy(book, tmp_path / "books")
    said = printed_alone(tmp_path, A_LONG_SESSION.replace(
        "from builder_notebook import *",
        "from builder_notebook import *\nfrom sql_builder import SQLBuilder"))
    assert "SQL Builder can't use ROUNDX" in said and "kept.hql" in said
    not_there = r"Toolbox|onboarding|\bProject|\bStatement|Decision|\bshapes?\b"
    named = {line for line in said.split("\n") if re.search(not_there, line)}
    assert named == {
        "To make it a table, give the .hql file to the person with the whole Toolbox."}


def damaged(folder: Path, how: str) -> None:
    """Damage a folder out of an export, in one of the ways its check of itself finds."""
    if how == "no version":
        (folder / "version.txt").unlink()
    elif how == "another version file":
        (folder / "version.txt").write_text("mine\n", encoding="utf-8")
    elif how == "a file more":
        (folder / "mine.py").write_text("", encoding="utf-8")
    elif how == "a file changed":
        (folder / "steps.py").write_bytes((folder / "steps.py").read_bytes() + b"\n# mine\n")
    else:
        (folder / "core" / "__init__.py").unlink()


@pytest.mark.parametrize("how", ["no version", "another version file", "a file more",
                                 "a file changed", "no __init__.py"])
def test_alone_no_import_stop_or_warning_names_the_toolbox(tmp_path: Path, how: str) -> None:
    damaged(exported_alone(tmp_path), how)
    _, said = import_alone(tmp_path)
    assert "sql_builder" in said and "What happened:" in said
    assert re.findall(r"the Toolbox|Toolbox version|Statement|Project", said) == []


# --- Its own first page, and its check of itself ----------------------------------------------


def test_its_version_is_the_toolboxs() -> None:
    text = (FOLDER / "version.txt").read_text(encoding="utf-8")
    assert text == f"{toolbox_registry.SQL_BUILDER_PRODUCT} {VERSION}\n"


def test_its_license_is_the_repos() -> None:
    assert (FOLDER / "LICENSE").read_text(encoding="utf-8") == (
        ROOT / "LICENSE").read_text(encoding="utf-8")


def test_its_requirements_are_what_it_imports_at_the_versions_dev_tests_on() -> None:
    pins = re.compile(r"^([\w.-]+)==([\w.]+)$", re.MULTILINE)
    asked = dict(pins.findall((FOLDER / "requirements.txt").read_text(encoding="utf-8")))
    dev = dict(pins.findall((ROOT / "requirements-dev.txt").read_text(encoding="utf-8")))
    allowed = {library for path in FILES for library in toolbox_registry.may_import(
        path.relative_to(FOLDER.parent).as_posix())}
    assert set(asked) == allowed == {"sqlglot", "ipywidgets"}
    assert asked == {name: dev[name] for name in asked}


def test_its_readme_shows_how_to_set_it_up_and_what_it_cant_do() -> None:
    text = " ".join((FOLDER / "README.md").read_text(encoding="utf-8").split())
    for said in ("from sql_builder import SQLBuilder", "requirements.txt", "`inputs/`",
                 "`outputs/`", "a login that can only read", "the branch `main`",
                 f"the first {files.ROWS_READ} of a file",
                 "the computer the notebook runs on"):
        assert said in text, said


def test_the_readmes_lines_set_up_a_place_where_it_works(tmp_path: Path) -> None:
    """What its first lines say is done here, but for git's init. The others commit, push and
    install, which no test may."""
    text = (FOLDER / "README.md").read_text(encoding="utf-8")
    blocks = [[line.strip() for line in block.strip().splitlines()]
              for block in re.findall(r"```(?:bash|text)\n(.*?)```", text, re.DOTALL)]
    (init, copy, ignore), *_, [install] = blocks
    place = init.removeprefix("git init ")
    assert copy == f"cp -r sqlglot_composer/sql_builder {place}/"
    assert ignore == f"printf 'inputs/\\noutputs/\\n' > {place}/.gitignore"
    assert blocks[1][0] == f"cd {place}"
    assert [line.split()[1] for line in blocks[1][1:]] == ["add", "commit", "remote", "push"]
    (tmp_path / place).mkdir()
    copy_alone(tmp_path / place)
    assert (tmp_path / place / install.split()[-1]).is_file()
    assert printed_alone(tmp_path / place, "from sql_builder import SQLBuilder; print('ok')"
                         ) == "ok"


# What the README's one question has a person press and type, and the rows it gives.
ITS_QUESTION = """
from builder_notebook import *
from sql_builder import SQLBuilder

builder = SQLBuilder()
press(builder, "Filter")
set_to(builder, "Condition 1: column", "status")
set_to(builder, "Condition 1: value", "SUCCESS")
press(builder, "Join")
set_to(builder, "Join the table", "jobs")
set_to(builder, "Match 1: column before", "job_id")
set_to(builder, "Match 1: other table's column", "job_id")
set_to(builder, "Bring team", True)
press(builder, "Group and total")
set_to(builder, "Group by run_id", False)
set_to(builder, "Group by team", True)
set_to(builder, "Total 1: name", "minutes")
set_to(builder, "The table you save is called", "team_minutes")
press(builder, "Save all")
assert note_of(builder).startswith("Done. "), note_of(builder)
[final] = builder.drawing.finals().values()
print(final["rows"], [name for name, _ in final["columns"]])
"""


def test_the_readmes_one_question_gives_the_rows_it_says(tmp_path: Path) -> None:
    copy_alone(tmp_path)
    copy_the_helper(tmp_path)
    assert printed_alone(tmp_path, ITS_QUESTION) == (
        "[['data', 12], ['finance', 75]] ['team', 'minutes']")
    assert {path.name for path in (tmp_path / "outputs").iterdir()} == {
        "team_minutes.hql", "team_minutes.txt", "team_minutes.xlsx"}
    text = " ".join((FOLDER / "README.md").read_text(encoding="utf-8").split())
    assert "say data 12 and finance 75" in text


def exported_alone(at: Path) -> Path:
    """The folder copied out of an export, its version.txt listing each file's hash."""
    folder = copy_alone(at)
    hashes = {path.relative_to(folder).as_posix(): checks.git_hash(path.read_bytes())
              for path in folder.rglob("*") if path.is_file() and path.name != "version.txt"}
    (folder / "version.txt").write_text(
        export_clean.sql_builder_version_text(VERSION, hashes), encoding="utf-8", newline="\n")
    return folder


def import_alone(at: Path) -> tuple[str, str]:
    """What importing the folder alone prints, its version last, and what it warns or stops
    with."""
    done = export_clean.fresh_python(
        at, UNSEEN + "import sql_builder; print(sql_builder.VERSION)")
    return without_the_newer_note(done.stdout).strip(), done.stderr


def test_an_exported_folder_alone_checks_itself_and_imports(tmp_path: Path) -> None:
    exported_alone(tmp_path)
    assert import_alone(tmp_path) == (f"SQL Builder {VERSION}", "")


@pytest.mark.parametrize("missing", ["steps.py", "core/trees.py", "workbooks/hive.py"])
def test_alone_a_missing_file_stops_the_import_by_its_name(tmp_path: Path,
                                                           missing: str) -> None:
    (exported_alone(tmp_path) / missing).unlink()
    _, stopped = import_alone(tmp_path)
    assert "ImportError: sql_builder stopped on import:" in stopped
    assert f"What happened:  {missing} is missing from the sql_builder folder." in stopped


def test_alone_without_its_check_the_import_says_so(tmp_path: Path) -> None:
    (copy_alone(tmp_path) / "checks.py").unlink()
    _, stopped = import_alone(tmp_path)
    assert "ImportError: sql_builder stopped on import:" in stopped
    assert "What happened:  checks.py is missing from the sql_builder folder." in stopped


def test_alone_without_sqlglot_the_import_names_sql_builder(tmp_path: Path) -> None:
    copy_alone(tmp_path)
    done = export_clean.fresh_python(
        tmp_path, "import sys; sys.modules['sqlglot'] = None; import sql_builder")
    assert "ImportError: sql_builder stopped on import:" in done.stderr
    assert "SQL Builder needs sqlglot, and this Python can't import it." in done.stderr
    assert "sqlglot Composer" not in done.stderr


def test_the_toolbox_without_the_folder_says_to_copy_it_whole(tmp_path: Path) -> None:
    """Someone who moves the folder out, in place of copying it, breaks the Toolbox."""
    toolbox = tmp_path / toolbox_registry.FOLDER
    shutil.copytree(FOLDER.parent, toolbox, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.rmtree(toolbox / "sql_builder")
    stopped = export_clean.fresh_python(tmp_path, "import sqlglot_composer").stderr
    assert "ImportError: sqlglot_composer stopped on import:" in stopped
    assert ("What happened:  sql_builder/ is missing from the sqlglot_composer folder."
            in stopped)
    assert "copy the whole folder in again from the download" in stopped


WHEN = datetime.datetime(2026, 10, 2, 14, 5)


def test_the_export_lists_the_folders_files_in_its_own_version_file(tmp_path: Path) -> None:
    """With no export time in it, so an export changes it only when a file in the folder
    changes (ADR 0013)."""
    export_clean.build(ROOT, tmp_path / "clean", WHEN, "0" * 40)
    folder = tmp_path / "clean" / toolbox_registry.FOLDER / "sql_builder"
    text = (folder / "version.txt").read_text(encoding="utf-8")
    listed = dict(reversed(line.split("  ")) for line in text.splitlines()
                  if re.fullmatch(r"[0-9a-f]{40}  \S+", line))
    assert text.startswith(f"SQL Builder {VERSION}\n") and "exported" not in text.split("#")[0]
    assert sorted(listed) == sorted(path.relative_to(FOLDER).as_posix()
                                    for path in FOLDER.rglob("*") if path.is_file()
                                    and "__pycache__" not in path.parts
                                    and path.name != "version.txt")
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copytree(folder, alone / "sql_builder")
    assert import_alone(alone) == (f"SQL Builder {VERSION}", "")
