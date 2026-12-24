"""Reading a text for each call of the Toolbox it names, and whether 9 has it.

A call counts wherever it is written: a message or a docstring of the Toolbox, a page's prose,
a notebook's cell. The owner in front of it says whose it is: `project` a Project, `onboarding`,
`admin` and `lineage` the modules, and `table`, or any name the text gives a table, a Saved
table.
"""

from __future__ import annotations

import ast
import html
import inspect
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path

from words_of_8_x import methods_of

import sqlglot_composer
from sqlglot_composer import Project, SavedTable, Table, admin, lineage, onboarding

# A call's owner, its name and its opening bracket. JavaScript's are camelCase, so not read.
CALL = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\.([a-z_][a-z0-9_]*)\(")
# A name a text gives a table: imported from its file, or assigned one.
TABLE_IMPORTED = re.compile(r"\bfrom tables\.\w+\.\w+ import (\w+)(?: as (\w+))?")
TABLE_ASSIGNED = re.compile(r"\b(\w+) = (?:SavedTable\(|Table\(|project\.table\()")
# A module of tables/, which a text may give the same name as its table.
MODULE_IMPORTED = re.compile(r"\bfrom tables\.\w+ import (\w+(?:, \w+)*)")
IMPORTED = re.compile(r"\bfrom sqlglot_composer import\s+(\([^)]*\)|[^\n`<'\").]*)")
HELP = re.compile(r"\bhelp\((\w+)(?:\.(\w+))?\)")
# What 8.13 called by name alone, or a message may name with no `project.` in front, that 9 has
# under no owner.
GONE = re.compile(
    r"\b(?:export_hive|seed_copy|write_table_reference|check_references|new_table"
    r"|remove_table|add_references|remove_reference|run_tables|seed_tables|scan_hive"
    r"|remove_conversion|do_next|batch_tables|compare_batch|promoted_tables|write_decisions"
    r"|run_workflow|reference_from_logic|new_run_value|remove_scheduled_run|rename_table"
    r"|export_run_lineage|export_run_hive|describe_logic)\b")


def members(owner: object) -> dict[str, Callable[..., object]]:
    """What can be called on an owner, by its name."""
    if isinstance(owner, type):
        return {name: getattr(owner, name) for kind in owner.__mro__[:-1]
                for name in methods_of(kind)}
    names = getattr(owner, "__all__", None) or [
        name for name, value in vars(owner).items()
        if inspect.isfunction(value) and not name.startswith("_")]
    return {name: getattr(owner, name) for name in names}


OF_A_TABLE = members(Table) | members(SavedTable)
# What stands for an f-string's value. In front of a call it is a table: "{name}.export()".
VALUE = "a_value"
OWNERS = {
    "project": members(Project), "Project": members(Project), "onboarding": members(onboarding),
    "admin": members(admin), "lineage": members(lineage), "table": OF_A_TABLE,
    "SavedTable": OF_A_TABLE, VALUE: OF_A_TABLE,
}


def arguments(text: str, opening: int) -> str | None:
    """What is between the bracket at `opening` and the one that closes it, or None."""
    depth = 0
    for place in range(opening, len(text)):
        depth += {"(": 1, ")": -1}.get(text[place], 0)
        if depth == 0:
            return text[opening + 1:place]
    return None


def keywords(written: str | None) -> list[str]:
    """The keywords a call is written with; none for one that isn't Python."""
    try:
        call = ast.parse(f"f({written})", mode="eval").body
    except (SyntaxError, ValueError):
        return []
    if not isinstance(call, ast.Call):
        return []
    return [word.arg for word in call.keywords if word.arg]


def refused_keywords(member: Callable[..., object], written: str | None) -> list[str]:
    """Each keyword of a written call that the call doesn't take."""
    takes = inspect.signature(member).parameters
    if any(one.kind is one.VAR_KEYWORD for one in takes.values()):
        return []
    return [word for word in keywords(written) if word not in takes]


def calls_9_lacks(text: str) -> set[str]:
    """Each call and import the text names that 9 hasn't: `project.load()`, `export_hive`,
    `table.promote(to=)` for a keyword it doesn't take, and `import project`."""
    tables = {alias or name for name, alias in TABLE_IMPORTED.findall(text)}
    tables |= set(TABLE_ASSIGNED.findall(text))
    tables -= {name for names in MODULE_IMPORTED.findall(text) for name in names.split(", ")}
    owners = dict.fromkeys(tables, OF_A_TABLE) | OWNERS
    lacks = set(GONE.findall(text))
    for found in CALL.finditer(text):
        owner, name = found.groups()
        if owner not in owners or name == VALUE:
            continue
        if name not in owners[owner]:
            lacks.add(f"{owner}.{name}()")
            continue
        words = refused_keywords(owners[owner][name], arguments(text, found.end() - 1))
        lacks |= {f"{owner}.{name}({word}=)" for word in words}
    for owner, name in HELP.findall(text):
        known = (name in owners.get(owner, OF_A_TABLE) if name
                 else owner != "project" and hasattr(sqlglot_composer, owner))
        if not known:
            lacks.add(f"help({owner}.{name})" if name else f"help({owner})")
    for names in IMPORTED.findall(text):
        code = re.sub(r"#[^\n]*", "", names)
        for name in re.findall(r"(?:^|[,(])\s*(\w+)", code):
            if name == "project" or not hasattr(sqlglot_composer, name):
                lacks.add(f"import {name}")
    return lacks


def strings_of(source: str) -> Iterator[tuple[int, str]]:
    """Each string of a Python file, its docstrings among them, and the line it starts on. An
    f-string is one text, with VALUE where each value goes."""
    inside: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.JoinedStr):
            inside |= {id(part) for part in ast.walk(node) if part is not node}
            yield node.lineno, "".join(
                str(part.value) if isinstance(part, ast.Constant) else VALUE
                for part in node.values)
        elif (isinstance(node, ast.Constant) and isinstance(node.value, str)
              and id(node) not in inside):
            yield node.lineno, node.value


def text_of(path: Path) -> str:
    """A page, a notebook or a text file as its reader sees it."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".ipynb":
        return "\n\n".join("".join(cell["source"]) for cell in json.loads(text)["cells"])
    if path.suffix == ".html":
        text = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", text, flags=re.DOTALL)
        text = re.sub(r"</?(?:code|pre)\b[^>]*>", "`", text)
        return html.unescape(re.sub(r"<[^>]+>", "", text))
    return text
