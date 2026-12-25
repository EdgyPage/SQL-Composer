"""What the usability loop's SQL Builder scenarios have that the others haven't
(toolbox-9-build ticket 71): a folder with SQL Builder in it, a notebook worked by
`usability_notebook.py`, and a key of what was saved there. `usability_loop.py` calls it for a
scenario whose scenario.json says how its people have SQL Builder, `sql_builder`:

- "main": they have main, and an empty folder, WORK, to set SQL Builder up in (B1);
- "alone": WORK holds SQL Builder's folder, set up as its README says, and nothing else of main
  is there (B2 to B4);
- "toolbox": WORK holds the whole Toolbox, SQL Builder in it, and main is there too (B5).

Their keys hold, beside "tables", "files" and "gone": "saved", the queries left in a folder,
each by its name with the columns and rows it gives on the key's own tables, which sqlite3 works
out here, never SQL Builder; "places", a pattern for each place a file may be left; "unchanged",
the files given that must stay as they were; "first_cell_only", whether any Python typed beyond
the notebook's first cell fails the run; and "repo", whether WORK is a Git repo that gives a
colleague SQL Builder, as its README sets one up.
"""

from __future__ import annotations

import ast
import contextlib
import fnmatch
import hashlib
import json
import shutil
import sqlite3
import tempfile
from pathlib import Path

import export_clean
import notebook_runner
import sqlglot
import usability_notebook
from sqlglot import exp

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
TOOLBOX, SQL_BUILDER = "sqlglot_composer", "sql_builder"
# The folder a person works in, with SQL Builder or a place for it.
WORK = "sql-builder-work"
SET_UP_HOW = ("main", "alone", "toolbox")
# SQL Builder's README, from the folder that holds the Toolbox's.
README = f"{TOOLBOX}/{SQL_BUILDER}/README.md"
# The two folders its README keeps out of Git, a line for each.
IGNORED = ["inputs/", "outputs/"]
# Each file the run was given, and its hash, kept as it is prepared.
GIVEN = "given.json"
# Folders whose files are nobody's work: the loop's own, main, Git's, and what Python leaves.
NOT_THEIRS = ("_loop", "main", ".git", "__pycache__", ".ipynb_checkpoints")
# Each statement of the first cell, as SQL Builder's README and the Toolbox's give it.
FIRST_CELL = {f"from {SQL_BUILDER} import SQLBuilder", f"from {TOOLBOX} import SQLBuilder",
              "SQLBuilder()"}
# Each part of a run's folder a notebook needs, and the file of dev's it is a copy of.
NOTEBOOK_FILES = {"notebook.py": "usability_notebook.py",
                  "_loop/usability_screen.py": "usability_screen.py",
                  "_loop/notebook_runner.py": "notebook_runner.py"}


# --- What a run has ---------------------------------------------------------------------------


def toolbox_in(main_tree: Path) -> Path:
    """The Toolbox's folder of main's tree; a test's main tree has none whole, so dev's own
    stands in."""
    folder = main_tree / TOOLBOX
    return folder if (folder / SQL_BUILDER).is_dir() else ROOT / TOOLBOX


def set_up_the_folder(how: str, main_tree: Path, set_up: Path) -> None:
    """WORK in a scenario's set-up, with what a person there has of SQL Builder."""
    work, toolbox = set_up / WORK, toolbox_in(main_tree)
    work.mkdir(exist_ok=True)
    left_out = shutil.ignore_patterns("__pycache__")
    if how == "alone":
        shutil.copytree(toolbox / SQL_BUILDER, work / SQL_BUILDER, ignore=left_out)
        (work / ".gitignore").write_text("".join(f"{line}\n" for line in IGNORED),
                                         encoding="utf-8")
    elif how == "toolbox":
        shutil.copytree(toolbox, work / TOOLBOX, ignore=left_out)


def give_a_notebook(run: Path) -> None:
    """The hands and eyes for a notebook, in a run's folder, and a note of each file the run is
    given, to tell later what its people left."""
    for name, source in NOTEBOOK_FILES.items():
        shutil.copyfile(TOOLS / source, run / name)
    (run / "_loop" / GIVEN).write_text(json.dumps(files_of(run), indent=1), encoding="utf-8")


def files_of(run: Path) -> dict[str, str]:
    """Each file of a run's folder that a person there could have made or changed, and its
    hash."""
    found = {}
    for path in sorted(run.rglob("*")):
        relative = path.relative_to(run)
        if path.is_file() and not set(relative.parts) & set(NOT_THEIRS):
            found[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def notebook_lines(python: Path) -> list[str]:
    """The line of a phase's message that says how to work a notebook here, with each thing
    `notebook.py` does."""
    told = usability_notebook.__doc__.split("\n\n", 2)[2].rstrip()
    return [
        "- `notebook.py`, in your work folder: JupyterLab can't open here, so this is your "
        f"eyes and hands in a notebook. Run it from your work folder, as `{python} notebook.py "
        "<what you do> <its words>`, one thing at a time, and read the screen it shows you "
        "before the next:", "", *told.splitlines()]


def play(run: Path, acts: list[list[str]]) -> str:
    """Do `acts` at a prepared run's notebook, each as `notebook.py` takes it, in a Python of
    their own, and give the screen after the last, whole. One that can't be done stops it."""
    done = export_clean.fresh_python(run, (
        "import sys; sys.path.insert(0, '.'); import notebook\n"
        f"print('\\n'.join(notebook.play({[*acts, ['look']]!r})))"))
    if done.returncode:
        raise AssertionError(done.stderr)
    return done.stdout


# --- What a run left --------------------------------------------------------------------------


def rows_of_saved_sql(sql: str, tables: dict[str, dict[str, list]]
                      ) -> tuple[list[str], list[list[object]]]:
    """The columns and rows a query of Hive's gives on `tables`, each by its name alone,
    whichever database the query says, worked out by sqlite3."""
    query = sqlglot.parse_one(sql, read="hive")
    named = {each.alias for each in query.find_all(exp.CTE)}
    for table in query.find_all(exp.Table):
        if table.name not in named and table.name.lower() not in tables:
            raise ValueError(f"it reads {table.name}, a table nobody has")
        table.set("db", None)
    with contextlib.closing(sqlite3.connect(":memory:")) as held:
        for name, table in tables.items():
            held.execute(f"CREATE TABLE {name} ({', '.join(table['columns'])})")
            places = ", ".join("?" for _ in table["columns"])
            held.executemany(f"INSERT INTO {name} VALUES ({places})", table["rows"])
        answered = held.execute(query.sql(dialect="sqlite"))
        columns = [each[0] for each in answered.description]
        return columns, [list(row) for row in answered.fetchall()]


def files_left_astray(run: Path, places: list[str]) -> list[str]:
    """Each file made, changed or taken away in a run where `places` lets none be."""
    given = json.loads((run / "_loop" / GIVEN).read_text(encoding="utf-8"))
    now = files_of(run)
    touched = {path for path in {*given, *now} if given.get(path) != now.get(path)}
    for place in places:
        touched -= set(fnmatch.filter(touched, place))
    return sorted(touched)


def files_changed(run: Path, unchanged: list[str]) -> list[str]:
    """Each file given that should have stayed as it was, and didn't."""
    given = json.loads((run / "_loop" / GIVEN).read_text(encoding="utf-8"))
    now = files_of(run)
    return [path for path in unchanged if given[path] != now.get(path)]


def cells_typed(run: Path) -> list[str]:
    """Each piece of Python in a notebook of WORK, or run there, that isn't its first cell's,
    by its first line. The line that installs what SQL Builder needs is no Python."""
    cells = []
    for path in sorted((run / WORK).glob("*.ipynb")):
        cells += notebook_runner.code_cells(path)
    cells += [each["ran"] for each in _history(run) if each["ran"]]
    typed = []
    for code in dict.fromkeys(cells):
        if code.strip() and not usability_notebook.INSTALL.fullmatch(code.strip()):
            typed += [line for line in _statements(code) if line not in FIRST_CELL]
    return typed


def _statements(code: str) -> list[str]:
    """Each statement of a cell, on one line; the cell's first line where it can't be read."""
    try:
        return [ast.unparse(each).split("\n")[0] for each in ast.parse(code).body]
    except SyntaxError:
        return [code.strip().split("\n")[0]]


def _history(run: Path) -> list[dict[str, object]]:
    path = run / "_loop" / "notebook" / usability_notebook.HISTORY
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def raised(run: Path) -> bool:
    """Whether SQL Builder's own code raised at a press: a bug, which a screen doesn't show."""
    return (run / "_loop" / "notebook" / usability_notebook.ERRORS).is_file()


# --- A repo set up for others -----------------------------------------------------------------


def _text_of(path: Path) -> bytes:
    """A file's bytes, its line ends as Git holds them."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def repo_problems(run: Path) -> list[str]:
    """What is wrong with the repo a run made of WORK to give others SQL Builder: what is
    committed is copied out, as a colleague's clone holds it, and SQL Builder started there."""
    work, folder = run / WORK, toolbox_in(run / "main") / SQL_BUILDER
    if not (work / ".git").is_dir():
        return [f"{WORK} is no Git repo"]
    problems = []
    with tempfile.TemporaryDirectory() as place:
        cloned = Path(place) / "cloned"
        try:
            export_clean.git(run, "clone", "--quiet", str(work), str(cloned))
        except export_clean.ExportRefused as why:
            return [f"{WORK} can't be cloned: {why}"]
        for path in sorted(folder.rglob("*")):
            relative = path.relative_to(folder)
            copied = cloned / SQL_BUILDER / relative
            if path.is_dir() or "__pycache__" in relative.parts:
                continue
            if not copied.is_file() or _text_of(copied) != _text_of(path):
                problems.append(f"{SQL_BUILDER}/{relative.as_posix()} isn't committed as it is")
        problems += _ignore_problems(cloned)
        if not problems:
            started = export_clean.fresh_python(
                cloned, f"from {SQL_BUILDER} import SQLBuilder; print(SQLBuilder())")
            if started.returncode:
                problems.append(f"SQL Builder doesn't start there: {started.stderr[-300:]}")
    if not any(each["showed_controls"] for each in _history(run)):
        problems.append("no notebook showed SQL Builder")
    return problems


def _ignore_problems(cloned: Path) -> list[str]:
    """Whether the repo keeps the two folders of people's rows out of Git."""
    ignore = cloned / ".gitignore"
    lines = ignore.read_text(encoding="utf-8").split() if ignore.is_file() else []
    named = [f"{line.strip('/')}/" for line in lines]
    problems = [f".gitignore doesn't name {folder}" for folder in IGNORED
                if folder not in named]
    return problems + [f"{folder} is committed" for folder in IGNORED
                       if (cloned / folder).is_dir()]
