"""What the Copilot files teach is Toolbox 9's (Toolbox 9, ticket 31).

A table is one file, tables/<database>/<table>.py; an action is one call of a Project, a table
or `onboarding`, and its answers are Decision lines in the table's file; and `from
sqlglot_composer import Project, SavedTable, Table` is the one import. So no file names a part
of 8.x that 9 lacks (a Workflow's notebook, references/, the decisions cell), no file sends the
user to a file that was cut, each call a file quotes exists in 9 and takes the arguments it is
given, and each action of 9 is taught in a file its Index row loads.

tests/test_copilot_files.py holds what each file is made of, and runs its blocks.
"""

from __future__ import annotations

import ast
import inspect
import re
from collections.abc import Callable, Iterator
from pathlib import Path

import copilot_files
import pytest

import sqlglot_composer
from conftest import ROOT
from sqlglot_composer import Project, SavedTable, admin, lineage, onboarding

FILES = sorted((ROOT / "copilot").glob("*.txt"))
NUMBERS = {path.name[:2] for path in FILES}
START_HERE = "00_start_here.txt"
BLOCK = re.compile(r"```python\n(.*?)```", re.DOTALL)
SPAN = re.compile(r"`([^`]+)`")
EACH_FILE = pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)

# What 8.x had and 9 lacks, by what a Copilot file wrote of it.
RETIRED = {
    "a file in references/": r"\breferences/|\bfrom references\b|\breferences\.\w",
    "8.x's project module": r"from sqlglot_composer import[^\n]*\bproject\b",
    "a working name": r"\b(?:project|tables)_9\b",
    "a Workflow's notebook": r"\badmin/workflows\b|\brun_workflow\b|\bdo_next\b"
                             r"|\bWorkflow notebooks?\b",
    "a named Workflow": r"\b(?:convert|promote|schedule|references|new_table|upgrade"
                        r"|change_a_saved_table) Workflow\b",
    "a names or decisions cell": r"\bnames cell\b|\bdecisions cell\b|\bDECISIONS\b",
    "a Table notebook": r"\bTable notebooks?\b|\blogic cell\b|^# logic$",
    "a Table reference": r"\bTable references?\b",
    "the loop's START_FROM": r"\bSTART_FROM\b",
    "the Seed": r"\bSEED\b|\b[Ss]eed(?:s|ed|ing)?\b",
    "run_values.json": r"\brun_values\.json\b",
}

# Each action of 9, by the call or the words that teach it, and the file rewritten to teach it.
TAUGHT = [
    ("01", "from sqlglot_composer import Project"),
    ("01", "Project.start()"),
    ("01", "project.check()"),
    ("01", "project.table("),
    ("02", "onboarding.add_table("),
    ("02", "tables/ops/job_runs.py"),
    ("06", "= SavedTable("),
    ("06", "KIND = "),
    ("06", "WRITE = "),
    ("06", ".preview(query)"),
    ("06", ".create(execute)"),
    ("06", ".write(execute)"),
    ("06", ".export()"),
    ("07", "onboarding.convert("),
    ("08", "onboarding.compare("),
    ("08", ".lineage()"),
    ("18", "project.new_scheduled_run("),
    ("18", "project.build_run("),
    ("18", "project.collate_run_logs()"),
    ("22", "onboarding.convert_workbook("),
    ("22", "filters="),
    ("25", ".change(execute"),
    ("25", "project.change_column("),
    ("25", ".remove()"),
]
# What the cut files taught that 9 still has, in whichever file took it.
TAUGHT_SOMEWHERE = [".promote()", "project.upgrade()", "project.new_block(", "run_value(",
                    "hivevar("]
# What a user types, as an Index row of file 00 quotes it, and the call the file it loads holds.
LOADS = [
    ("start a Project", "Project.start()"),
    ("convert these scripts", "onboarding.convert("),
    ("promote to prod", ".promote()"),
    ("a notebook my scheduler runs", "project.new_scheduled_run("),
    ("rename a column", ".change(execute"),
]


def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def file_numbered(number: str) -> str:
    [path] = [path for path in FILES if path.name.startswith(f"{number}_")]
    return text_of(path)


# --- Nothing of 8.x -------------------------------------------------------------------------


@EACH_FILE
def test_no_file_names_a_part_of_8_x_that_9_lacks(path: Path) -> None:
    text = text_of(path)
    found = {what: hit.group(0) for what, pattern in RETIRED.items()
             if (hit := re.search(pattern, text, re.MULTILINE))}
    assert found == {}


@EACH_FILE
def test_no_file_sends_the_user_to_a_file_that_isnt_there(path: Path) -> None:
    text = text_of(path)
    named = {number for group in re.findall(r"\b[Ff]iles? (\d\d(?:(?:, | and |, and )\d\d)*)",
                                            text)
             for number in re.findall(r"\d\d", group)}
    named |= set(re.findall(r"\((\d\d)\)", text))
    assert named - NUMBERS == set()


def test_the_index_loads_only_files_that_are_there() -> None:
    rows = index_rows()
    assert rows
    for said, loaded in rows:
        assert loaded and set(loaded) <= NUMBERS, said


def test_file_00_and_rule_a10_name_no_number_of_a_cut_file() -> None:
    always = copilot_files.block(copilot_files.ALWAYS)
    [a10] = re.findall(r"^- \*\*A10\*\* .*?(?=^- |\Z)", always, re.DOTALL | re.MULTILINE)
    for text in (a10, file_numbered("00")):
        assert re.findall(r"(?<![\w.,/'\-])(?:13|14|16|17)(?![\w/'\-])", text) == []


# --- Each call is one of 9's ----------------------------------------------------------------


def calls_in(text: str) -> Iterator[ast.Call]:
    """Each call a file quotes: in its Python blocks and between backticks, where that is
    Python."""
    spans = [" ".join(span.split()) for span in SPAN.findall(BLOCK.sub("", text))]
    for code in [*BLOCK.findall(text), *spans]:
        try:
            tree = ast.parse(code)
        except SyntaxError:
            continue
        yield from (node for node in ast.walk(tree) if isinstance(node, ast.Call))


def quoted(call: ast.Call) -> tuple[bool, Callable[..., object]] | None:
    """The Toolbox's function a call names, and whether it is a method, called without its
    self; None where the call is the user's own, or Python's."""
    if isinstance(call.func, ast.Name):
        found = getattr(sqlglot_composer, call.func.id, None)
        return (False, found) if call.func.id in sqlglot_composer.__all__ else None
    if not isinstance(call.func, ast.Attribute):
        return None
    name, owner = call.func.attr, call.func.value
    modules = {"onboarding": onboarding, "admin": admin, "lineage": lineage}
    if isinstance(owner, ast.Name) and owner.id in modules:
        assert hasattr(modules[owner.id], name), f"{owner.id}.{name}"
        return False, getattr(modules[owner.id], name)
    if isinstance(owner, ast.Name) and owner.id in ("project", "Project"):
        assert hasattr(Project, name), f"{owner.id}.{name}"
        return name != "start", getattr(Project, name)
    # A table's own method: job_days.write(execute), or project.table("...").write(execute).
    if name in ("change", "create", "export", "hive", "lineage", "preview", "promote", "remove",
                "write"):
        return True, getattr(SavedTable, name)
    return None


def problem_with(call: ast.Call) -> str | None:
    """Why the Toolbox would refuse a call's arguments, or None. An argument a sentence leaves
    out is no problem: only one the function doesn't take."""
    found = quoted(call)
    if found is None:
        return None
    method, function = found
    if inspect.isclass(function):
        method, function = True, function.__init__
    given: list[object] = [None] if method else []
    given += [None for argument in call.args if not isinstance(argument, ast.Starred)
              and ast.unparse(argument) != "..."]
    keywords = {keyword.arg: None for keyword in call.keywords if keyword.arg}
    signature = inspect.signature(function)
    # `removed` takes the arguments of an older version, to refuse them.
    signature = signature.replace(parameters=[one for one in signature.parameters.values()
                                              if one.name != "removed"])
    try:
        signature.bind_partial(*given, **keywords)
    except TypeError as error:
        return f"{ast.unparse(call)}: {error}"
    return None


@EACH_FILE
def test_every_call_a_file_quotes_exists_in_9_and_takes_its_arguments(path: Path) -> None:
    assert [problem for call in calls_in(text_of(path))
            if (problem := problem_with(call))] == []


@pytest.mark.parametrize("code", [
    'onboarding.convert("slow", HIVE, tables=["a"])', 'project.table("a", "b")',
    "job_days.promote(prod=True)", 'admin.drop_table(job_days, sure=1)',
])
def test_a_call_with_an_argument_9_doesnt_take_is_found(code: str) -> None:
    [call] = calls_in(f"Run `{code}` once.")
    assert problem_with(call)


@EACH_FILE
def test_every_name_of_the_project_or_onboarding_a_file_writes_is_9s(path: Path) -> None:
    # A name in a table or a list of names, with no brackets after it, is read here too.
    text = text_of(path)
    methods = {name for name in dir(Project) if not name.startswith("_")} | {"root"}
    assert set(re.findall(r"\b[Pp]roject\.([a-z]\w*)", text)) <= methods
    assert (set(re.findall(r"\bonboarding\.([a-z]\w*)", text)) - {"ipynb"}
            <= set(onboarding.__all__))


# --- Each action of 9 is taught ---------------------------------------------------------------


@pytest.mark.parametrize(("number", "words"), TAUGHT)
def test_a_rewritten_file_teaches_9s_action(number: str, words: str) -> None:
    assert words in file_numbered(number)


@pytest.mark.parametrize("words", TAUGHT_SOMEWHERE)
def test_what_a_cut_file_taught_is_in_a_file_that_stays(words: str) -> None:
    assert [path.name for path in FILES if path.name != START_HERE and words in text_of(path)]


def index_rows() -> list[tuple[str, list[str]]]:
    """Each row of file 00's Index: what the user types, and the files to load's numbers."""
    index = file_numbered("00").split("## Index")[1].split("\n## ")[0]
    return [(said, re.findall(r"\d\d", loaded)) for said, loaded in
            re.findall(r"^\| P\d+ \| (.+) \| ([^|]+) \|$", index, re.MULTILINE)]


@pytest.mark.parametrize(("request_words", "call"), LOADS)
def test_the_file_an_index_row_loads_teaches_what_it_was_asked(request_words: str,
                                                               call: str) -> None:
    loaded = [numbers for said, numbers in index_rows() if request_words in said]
    assert loaded, f'no Index row quotes "{request_words}"'
    for numbers in loaded:
        assert any(call in file_numbered(number) for number in numbers), numbers
