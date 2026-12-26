"""What a user learns Toolbox 9 from: the README tutorial and the how-tos (toolbox-9-build
ticket 29).

They teach 9's one import, its layout of one file a table, and each call of a Project, of a
Saved table and of onboarding, and nothing of 8.x. The docs are read as a user reads them, and
run as `test_readme.py` and `test_how_tos.py` run them, on a Project on disk. What a step prints
isn't read here for 8.x's words: the engine's own messages still say "Table reference".
"""

from __future__ import annotations

import ast
import doctest
import re
from pathlib import Path

import how_to_page
import pytest
from conftest import ROOT
from markdown_sections import markdown_section
from test_how_tos import HOW_TOS, code_and_prose
from test_readme import python_blocks, run_the_readme
from words_of_8_x import calls_not_of_9, check_teaches_nothing_of_8_x, methods_of

from sqlglot_composer import (
    Project, SavedTable, onboarding, unchecked_column, unchecked_condition,
)

README = ROOT / "docs" / "clean-branch-readme.md"
UPGRADE_HOW_TO = how_to_page.HOW_TOS / "28_upgrade_your_project_to_a_new_toolbox_version.py"
WORKED_EXAMPLES = sorted(path for folder in ("statements", "building_blocks")
                         for path in (ROOT / "worked_examples" / folder).glob("*.py"))
THE_ONE_IMPORT = "from sqlglot_composer import Project, SavedTable, Table"


# --- Nothing of 8.x ---------------------------------------------------------------------------

WORKING_NAME = re.compile(r"\b(?:project|tables)_9\b")


def without_outputs(text: str) -> str:
    """The text without what its >>> steps print."""
    return "".join(part if isinstance(part, str) else part.source
                   for part in doctest.DocTestParser().parse(text))


def how_to_words(path: Path) -> str:
    """What a how-to says itself: its prose, its code and each file as its reader leaves it.
    What a step prints, and a file as an action wrote it, are the Toolbox's words."""
    pieces = how_to_page.with_file_blocks(how_to_page.docstring_of(path))
    return "\n".join(without_outputs(piece) if isinstance(piece, str) else piece.text
                     for piece in pieces if isinstance(piece, str) or not piece.written_by)


def readme_words() -> str:
    """The README's own words, but its Update section, which says what moved, and its Terms'
    entry for Table reference, the one place that may say what the engine's messages mean."""
    text = README.read_text(encoding="utf-8")
    text = text.replace(markdown_section(README, "Update"), "")
    return re.sub(r"^- \*\*Table reference\*\*.*?(?=^\S|^$)", "", without_outputs(text),
                  flags=re.DOTALL | re.MULTILINE)


def test_the_readme_teaches_nothing_of_8_x() -> None:
    check_teaches_nothing_of_8_x(readme_words())


# The Upgrade's how-to says what became of 8.x's files, so it names them.
@pytest.mark.parametrize("path", [path for path in HOW_TOS if path != UPGRADE_HOW_TO],
                         ids=lambda path: path.stem)
def test_a_how_to_teaches_nothing_of_8_x(path: Path) -> None:
    check_teaches_nothing_of_8_x(how_to_words(path))


@pytest.mark.parametrize("path", WORKED_EXAMPLES, ids=lambda path: path.stem)
def test_a_worked_example_names_no_project_call_9_lacks(path: Path) -> None:
    assert calls_not_of_9(path.read_text(encoding="utf-8")) == set()


@pytest.mark.parametrize("path", [README, *HOW_TOS], ids=lambda path: path.stem)
def test_no_doc_holds_a_module_s_working_name(path: Path) -> None:
    assert WORKING_NAME.findall(path.read_text(encoding="utf-8")) == []


# --- The start, and a Project's files ---------------------------------------------------------


def test_the_readme_teaches_the_one_import() -> None:
    assert THE_ONE_IMPORT in README.read_text(encoding="utf-8")


def test_how_to_1_leaves_a_project_of_9(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    failures, report = how_to_page.run_as_doctest(HOW_TOS[0])
    assert failures == 0, report
    assert (tmp_path / "admin" / "workbench.ipynb").is_file()
    assert not (tmp_path / "references").exists()


@pytest.fixture
def new_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    Project.start()
    return tmp_path


def test_readme_step_1_names_every_file_start_makes(new_project: Path) -> None:
    step = markdown_section(README, "1. Start a Project")
    made = [path.relative_to(new_project).as_posix() for path in new_project.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts]
    assert sorted(path for path in made if path not in step) == []


def test_the_readme_names_each_template_a_project_starts_with(new_project: Path) -> None:
    named = re.findall(r"^- `(\w+)`: ", markdown_section(README, "Templates"), re.MULTILINE)
    assert sorted(named) == sorted(
        path.stem for path in (new_project / "admin" / "templates").glob("*.py"))


def test_the_tutorial_leaves_one_file_a_table_with_its_hive_beside_it(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    failures, report = run_the_readme(tmp_path)
    assert failures == 0, report
    files = {path: path.read_text(encoding="utf-8")
             for path in (tmp_path / "tables").glob("*/*.py")}
    sources = [path for path, text in files.items() if re.search(r"^\w+ = Table\(", text, re.M)]
    saved = [path for path, text in files.items()
             if re.search(r"^\w+ = SavedTable\(", text, re.M)]
    assert sources, "the tutorial adds no source table"
    assert [path for path in saved if path.with_suffix(".hql").is_file()], (
        "no Saved table of the tutorial has its .hql beside it")
    assert [path for path in saved if path.with_suffix(".original.hql").is_file()], (
        "the tutorial converts no Hive")
    assert [*(tmp_path / "tables").rglob("*.ipynb")] == []


def code_alone(text: str) -> str:
    """A file's code, its comments and docstrings left out."""
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef)) and ast.get_docstring(node):
            node.body = node.body[1:]
    return ast.unparse(tree)


def test_the_readme_shows_the_saved_table_s_file_as_its_step_fills_it_in(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    failures, report = run_the_readme(tmp_path)
    assert failures == 0, report
    [shown] = [block for block in python_blocks(README.read_text(encoding="utf-8"))
               if "job_teams = SavedTable(" in block]
    file = tmp_path / "tables" / "mart_dev" / "job_teams.py"
    assert code_alone(shown) == code_alone(file.read_text(encoding="utf-8"))


def test_the_readme_names_only_copilot_files_the_folder_holds() -> None:
    named = set(re.findall(r"copilot/[\w/]+\.\w+", README.read_text(encoding="utf-8")))
    assert "copilot/00_start_here.txt" in named
    assert [path for path in sorted(named) if not (ROOT / path).is_file()] == []


# --- Each call of 9 is shown ------------------------------------------------------------------


def is_table_call(node: ast.AST) -> bool:
    """Whether the code is project.table(...)."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "table")


def calls_shown(path: Path) -> set[str]:
    """The calls of 9 a how-to's code makes, such as "SavedTable.promote": on a Project, by the
    name `project` or as Project(...); on a table, one given by project.table(...) or imported
    from its file; and on onboarding."""
    trees = [ast.parse(block) for block in code_and_prose(path)[0]]
    nodes = [node for tree in trees for node in ast.walk(tree)]
    tables = {target.id for node in nodes if isinstance(node, ast.Assign)
              and is_table_call(node.value)
              for target in node.targets if isinstance(target, ast.Name)}
    tables |= {alias.asname or alias.name for node in nodes if isinstance(node, ast.ImportFrom)
               and (node.module or "").startswith("tables.") for alias in node.names}
    found = set()
    for node in nodes:
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        owner, name = node.func.value, node.func.attr
        written = ast.unparse(owner)
        if written in ("project", "Project") or written.startswith("Project("):
            found.add(f"Project.{name}")
        elif written in tables or is_table_call(owner):
            found.add(f"SavedTable.{name}")
        elif written == "onboarding":
            found.add(f"onboarding.{name}")
    return found


CALLS = sorted([*(f"Project.{name}" for name in methods_of(Project)),
                *(f"SavedTable.{name}" for name in methods_of(SavedTable)),
                *(f"onboarding.{name}" for name in onboarding.__all__)])


@pytest.mark.parametrize("call", CALLS)
def test_a_how_to_shows_each_call_of_9(call: str) -> None:
    assert [path.stem for path in HOW_TOS if call in calls_shown(path)], (
        f"no how-to's code calls {call}")


def test_a_how_to_draws_a_table_in_sql_builder_and_converts_its_workbook() -> None:
    assert [path.stem for path in HOW_TOS if "SQLBuilder(" in how_to_words(path)
            and "onboarding.convert_workbook" in calls_shown(path)]


# --- The Example project the how-tos work in, and the Upgrade ---------------------------------


def test_the_how_tos_work_in_a_copy_of_9_s_example_project(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    how_to_page.example_project("intermediate")
    assert (tmp_path / "tables" / "mart_dev" / "team_days.py").is_file()
    assert not (tmp_path / "references").exists()


@pytest.mark.parametrize("doc", ["how-to 28", "README"])
def test_the_upgrade_docs_say_where_8_x_s_files_went(doc: str) -> None:
    text = (markdown_section(README, "Update") if doc == "README"
            else how_to_page.docstring_of(UPGRADE_HOW_TO))
    for name in ("8.10", "tables/", "admin/removed/", "admin/workbench.ipynb",
                 "admin/onboarding.ipynb"):
        assert name in text, f"{doc} doesn't name {name}"


def test_the_upgrade_how_to_has_a_step_to_go_back() -> None:
    # git restore alone leaves 9's files in the Project, which stop 8.10 and the next Upgrade.
    text = how_to_page.docstring_of(UPGRADE_HOW_TO)
    found = re.search(r"^### [^\n]*\bgo back\b[^\n]*\n(.*?)(?=^##)", text,
                      flags=re.DOTALL | re.MULTILINE | re.IGNORECASE)
    assert found, "how-to 28 has no step to go back"
    for name in ("git restore", "git clean", "`sqlglot_composer`"):
        assert name in found.group(1), f"the step to go back doesn't name {name}"


def test_the_upgrade_how_to_says_what_to_commit() -> None:
    # project.check() reads admin/removed/ to name each table an older convert got wrong.
    told = re.split(r"\n\n|\n- ", how_to_page.docstring_of(UPGRADE_HOW_TO))
    told = [text for text in told if re.search(r"\bcommit\b", text, flags=re.IGNORECASE)]
    assert any("admin/removed/" in text and "tables/" in text for text in told)


def test_the_upgrade_how_to_says_a_scheduler_needs_a_hql_files_new_path() -> None:
    paragraphs = how_to_page.docstring_of(UPGRADE_HOW_TO).split("\n\n")
    told = [" ".join(text.split()) for text in paragraphs]
    assert any("scheduler" in text and "`.hql`" in text for text in told)


# What a scheduler needs of the user, in the same words wherever an Upgrade is taught.
PAUSE = ("If a scheduler runs your Scheduled runs or a table's .hql, pause it before you "
         "delete the old folder.")
START_AGAIN = ("Start it again only when each box is ticked, each run has run once by hand, "
               "and the upgraded Project is committed.")
README_START_AGAIN = ("Done when every box in each checklist is ticked and project.check() "
                      "lists no UPGRADE mark. Then run each Scheduled run once by hand, "
                      "commit, and start the scheduler again.")


def upgrade_words(doc: str) -> str:
    """What one of the three pages says of an Upgrade to 9, on one line, without its
    backticks."""
    if doc == "CHANGES.md":
        text = markdown_section(ROOT / "CHANGES.md", "9.0")
    elif doc == "README":
        text = markdown_section(README, "Update")
    else:
        text = how_to_page.docstring_of(UPGRADE_HOW_TO)
    return " ".join(text.replace("`", "").split())


@pytest.mark.parametrize("doc", ["CHANGES.md", "README", "how-to 28"])
def test_each_upgrade_page_says_to_pause_the_scheduler_before_the_old_folder_goes(
        doc: str) -> None:
    words = upgrade_words(doc)
    assert PAUSE in words
    assert "until project.upgrade() has run" not in words


@pytest.mark.parametrize("doc, start_again", [
    ("CHANGES.md", START_AGAIN), ("README", README_START_AGAIN), ("how-to 28", START_AGAIN)])
def test_each_upgrade_page_says_when_to_start_the_scheduler_again(
        doc: str, start_again: str) -> None:
    # A run's box may say that a line stops it, and only a commit reaches the scheduler.
    assert start_again in upgrade_words(doc)


def test_the_readme_pauses_the_scheduler_in_its_first_step_and_starts_it_in_its_last() -> None:
    steps = re.split(r"(?m)^\d\. \*\*", markdown_section(README, "Update"))[1:]
    said = [" ".join(step.replace("`", "").split()) for step in steps]
    assert [PAUSE in step for step in said] == [True, False, False, False, False]
    assert README_START_AGAIN in said[-1]


def test_the_change_notes_send_the_user_to_each_checklist() -> None:
    assert ("Read each checklist it names, oldest first; from 8.10 there are four, the last "
            "admin/upgrade_9.0.md.") in upgrade_words("CHANGES.md")


@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
def test_the_upgrade_pages_say_that_convert_prints_the_code_for_a_tables_rows(doc: str) -> None:
    assert ("Once convert has made the table again, it prints the code that writes its rows "
            "again. Run that in admin/workbench.ipynb.") in upgrade_words(doc)


# What an Upgrade changes for a scheduler, a cron job or a script of the user's (ticket 91).
RUNS_THE_TOP_OF_EACH_FILE = (
    "A run that imports a table now runs the top of that table's file, and of each table it "
    "reads, so it needs the libraries, settings and rights those lines use.")


def schedulers_words(doc: str) -> list[str]:
    """Each paragraph or item of an Upgrade's page that speaks of a scheduler, on one line."""
    text = (markdown_section(ROOT / "CHANGES.md", "9.0") if doc == "CHANGES.md"
            else how_to_page.docstring_of(UPGRADE_HOW_TO))
    items = re.split(r"\n\n|\n- ", text)
    return [" ".join(item.replace("`", "").split()) for item in items if "scheduler" in item]


@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
def test_the_upgrade_pages_say_what_an_import_of_a_table_runs_now(doc: str) -> None:
    assert RUNS_THE_TOP_OF_EACH_FILE in upgrade_words(doc)


@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
def test_the_upgrade_pages_say_which_hive_file_a_schedulers_pattern_must_leave_out(
        doc: str) -> None:
    # tables/*/*.hql matched the tables' own files in 8.x, and matches the others' scripts too.
    assert any("<table>.original.hql" in item and "someone else's script" in item
               for item in schedulers_words(doc))


@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
def test_the_upgrade_pages_say_a_scheduler_finds_no_table_notebook(doc: str) -> None:
    assert any("Table notebook" in item for item in schedulers_words(doc))


@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
@pytest.mark.parametrize("said", [
    "gets one box a file",
    "each call of project in a run that needs your tables stops and names project.upgrade()",
    "stops where it finds no table to write",
])
def test_the_upgrade_pages_say_where_code_would_find_no_table(doc: str, said: str) -> None:
    assert said in upgrade_words(doc)


def test_the_change_notes_say_which_run_tables_notebook_stays() -> None:
    [item] = [item for item in schedulers_words("CHANGES.md")
              if "admin/run_tables.ipynb stays" in item]
    assert "run_execute" in item


# Where the Upgrade stopped for nothing, or its words misled (ticket 93). The checklist says the
# first of these in the same words, as tests/test_older_runs.py holds.
@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
@pytest.mark.parametrize("said", [
    "The Project's folder now takes the module name tables",
    "sys.path.insert(0, ...)",
])
def test_the_upgrade_pages_say_how_a_run_works_beside_pytables(doc: str, said: str) -> None:
    assert said in upgrade_words(doc)


@pytest.mark.parametrize("doc", ["CHANGES.md", "how-to 28"])
def test_the_upgrade_pages_say_a_databases_folder_is_in_small_letters(doc: str) -> None:
    # tables/ops/, for a table 8.x had as references/OPS__jobs.py.
    assert "small letters" in upgrade_words(doc)


def test_the_upgrade_how_to_says_where_to_find_a_version_that_is_gone() -> None:
    page = how_to_page.docstring_of(UPGRADE_HOW_TO)
    mistake = page.partition("### A version the Upgrade can't read\n")[2].partition("\n## ")[0]
    # As project.check() says it: a guessed version could make the Upgrade skip a step.
    assert "admin/admin_log.md" in mistake
    assert "guessed version" in mistake


# --- Brackets round an Unchecked piece (ticket 94) --------------------------------------------

ON_UNCHECKED_PIECES = {
    "help(unchecked_column)": unchecked_column.__doc__,
    "help(unchecked_condition)": unchecked_condition.__doc__,
    "the how-to": how_to_words(
        how_to_page.HOW_TOS / "03_build_and_run_a_first_statement.py"),
    "Copilot file 07": (ROOT / "copilot/07_convert_hive.txt").read_text(encoding="utf-8"),
}
IN_THE_TEXT = re.compile(r"""unchecked_(?:column|condition)\(\s*["']\(""")


@pytest.mark.parametrize("words", ON_UNCHECKED_PIECES.values(), ids=ON_UNCHECKED_PIECES)
def test_what_teaches_unchecked_pieces_shows_the_brackets_to_write_in_their_text(words: str
                                                                                ) -> None:
    """Beside another piece, an OR or an operator at the text's top is read with what stands
    next to it: 60 * x DIV 60."""
    assert IN_THE_TEXT.search(words)


def test_the_upgrade_how_to_says_to_put_back_a_script_that_is_gone() -> None:
    """The table is checked again then, where RIGHT_AS_IT_IS would only silence the check."""
    assert re.search(r"\bput (?:it|the script|each script) back\b",
                     " ".join(how_to_words(UPGRADE_HOW_TO).split()))
