"""What the Toolbox and tools/ define is used: no dead name, no private name reached across
files but the few listed, and every keyword of a public function passed somewhere.

A use is read with ast, never by running anything: a name or attribute in code, a string that
is exactly the name (getattr, mock.patch.object, __all__), a name in a doctest example, in a
docstring or in docs/clean-branch-readme.md, a name in the README's `code`, and a name in any
other string of several lines,
which is how the Templates and the admin notebooks hold their code. A file's own uses count
only from its code and its exact strings, so a name its own docstring mentions isn't kept
alive by that.
"""

from __future__ import annotations

import ast
import doctest
import inspect
import re
from collections.abc import Callable, Iterator
from pathlib import Path

import sqlglot_composer
from sqlglot_composer import admin, project

ROOT = Path(__file__).resolve().parents[2]
TOOLBOX = ROOT / "sqlglot_composer"
# Folders no use is read from: a virtual environment, the tracker, generated Example projects
# (tools/example_project_sources/ is read instead), old worktrees, and the frozen Projects of
# tests/upgrade_from/ and tests/in_use/.
LEFT_OUT = {".venv", ".scratch", ".eval-local", ".claude", "__pycache__", "example_projects",
            ".git", "upgrade_from", "in_use"}
IDENTIFIER = re.compile(r"[A-Za-z_]\w*")
PRIVATE_CONSTANT = re.compile(r"_[A-Z][A-Z0-9_]*")
EXAMPLES = doctest.DocTestParser()

# Names a file defines for something other than code to read: Python reads __all__.
READ_BY_NAME = {"__all__"}

# Defined and used nowhere: empty since ticket 16 of .scratch/toolbox-7/map.md. A name listed
# here needs a reason it stays; the test fails on one not listed, and on one listed that is used
# again or gone.
KNOWN_DEAD: set[tuple[str, str]] = set()

# Private names one file reaches in another, each for a reason. A new one fails the test;
# so does one listed here that no file reaches any more.
PRIVATE_SEAMS = {
    # Tests and tools reach these on purpose.
    ("engine", "_LOWEST"): "sqlglot's range, which the version test holds the pin inside",
    ("engine", "_BELOW"): "sqlglot's range, which the version test holds the pin inside, and "
                          "dev's Example database's executor names in its fix",
    ("engine", "_PIN"): "the pin the version test compares, the snapshot and the Hive "
                        "corpus golden are kept for, and dev's Example database's executor "
                        "names in its fix",
    ("engine", "_NEWEST_TESTED"): "the newest sqlglot CI runs, which the CI test compares and "
                                  "the snapshot and the Hive corpus golden are kept for",
    ("running", "_self_check"): "swapped out by a test to show nothing unchecked is sent",
    ("tables", "_SET_IT"): "a fix text a test checks against the admin module",
    ("tables", "_FOLDERS"): "the folders taken in one Python, which every test gives back",
    ("unchecked", "_ALTERED_BY"): "fix texts a test checks against the admin module",
    ("writing", "_REPLAY"): "the replay table a sqlglot check reads",
    ("graph", "_version"): "pinned by the page tools so pages don't name a dev version",
    # The Toolbox reaches these across its own files.
    # toolbox-9-build ticket 05: SavedTable.export() writes the .hql with running.py's pieces.
    ("running", "_steps_held"): "SavedTable.export() heads its .hql with it",
    ("running", "_HIVE_FILE_END"): "SavedTable.export() names its .hql with it",
    ("running", "_values_worked_out"): "SavedTable.export() says where its Hivevars are "
    "with it",
    # toolbox-9-build ticket 34: the engine stays unchanged.
    ("tables", "_same_type"): "a column change compares types as check_table_reference "
    "does, ignoring case and all whitespace, including inside nested types",
}

# Keywords of a public function nothing passes: empty since ticket 16 added
# tests/test_opt_outs.py. A keyword added later wants a test, not a place here.
UNTESTED_KEYWORDS: set[tuple[str, str]] = set()


def _python_files() -> list[Path]:
    """Every .py file a use is read from, but this one, whose lists name what they list."""
    return sorted(path for path in ROOT.rglob("*.py")
                  if not LEFT_OUT & set(path.relative_to(ROOT).parts)
                  and path != Path(__file__).resolve())


def _docstrings(tree: ast.Module) -> set[int]:
    """The ids of the string constants that are docstrings."""
    found = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            found.add(id(body[0].value))
    return found


def _code_names(tree: ast.AST) -> Iterator[str]:
    """Each name code reads: a name, an attribute, a name imported."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            yield node.id
        elif isinstance(node, ast.Attribute):
            yield node.attr
        elif isinstance(node, ast.ImportFrom):
            yield from (alias.name for alias in node.names)


def _example_trees(text: str) -> Iterator[ast.Module]:
    """Each doctest example in `text` that is Python, parsed."""
    for example in EXAMPLES.get_examples(text):
        try:
            yield ast.parse(example.source)
        except SyntaxError:
            continue


def _strings(tree: ast.Module) -> Iterator[ast.Constant]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node


def _uses(tree: ast.Module) -> tuple[set[str], set[str]]:
    """The names a file uses: from its code and exact strings, and from all of it."""
    docs = _docstrings(tree)
    own = set(_code_names(tree))
    own |= {node.value for node in _strings(tree) if IDENTIFIER.fullmatch(node.value)}
    every = set(own)
    for node in _strings(tree):
        if ">>>" in node.value:
            every |= {name for example in _example_trees(node.value)
                      for name in _code_names(example)}
        elif "\n" in node.value and id(node) not in docs:
            every |= set(IDENTIFIER.findall(node.value))
    return own, every


README = ROOT / "docs" / "clean-branch-readme.md"
TREES = {path: ast.parse(path.read_text(encoding="utf-8")) for path in _python_files()}
OWN, EVERY = {}, {}
for _path, _tree in TREES.items():
    OWN[_path], EVERY[_path] = _uses(_tree)
_readme = README.read_text(encoding="utf-8")
EVERY[README] = ({name for example in _example_trees(_readme) for name in _code_names(example)}
                 | set(IDENTIFIER.findall(" ".join(re.findall(r"`([^`\n]+)`", _readme)))))
# Every doctest example in the repo's files and the README, parsed: calls are read from these
# as from code.
EXAMPLE_TREES = [example for tree in TREES.values() for node in _strings(tree)
                 if ">>>" in node.value for example in _example_trees(node.value)]
EXAMPLE_TREES += list(_example_trees(_readme))


def _definitions(path: Path) -> Iterator[str]:
    """Each module-level function, class and constant `path` defines."""
    for node in TREES[path].body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node.name
        elif isinstance(node, ast.Assign):
            yield from (target.id for target in node.targets if isinstance(target, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            yield node.target.id


def _dead() -> set[tuple[str, str]]:
    """Each name the Toolbox or tools/ defines that no file uses, as (file, name)."""
    dead = set()
    for path in [*sorted(TOOLBOX.rglob("*.py")), *sorted((ROOT / "tools").glob("*.py"))]:
        for name in _definitions(path):
            if name in READ_BY_NAME or (name.startswith("__") and name.endswith("__")):
                continue
            if name not in OWN[path] and not any(
                    name in names for other, names in EVERY.items() if other != path):
                dead.add((path.relative_to(ROOT).as_posix(), name))
    return dead


def test_nothing_is_defined_that_nothing_uses() -> None:
    assert _dead() == KNOWN_DEAD


# What the Toolbox defines and reads nowhere itself, each for a reader outside it.
READ_OUTSIDE_THE_TOOLBOX = {
    "core/describe.py StandIn": "the stand-in warehouse the tests and tools ask",
    "core/describe.py _lookup_name": "StandIn's own",
    "sql_builder/hive_executor.py executor_counts_right": "dev's Example database's executor",
    "sql_builder/workbooks/hive.py map_text": "the Formula workbook examples' tool",
    "sql_builder/workbooks/hive.py NOTE_HEADINGS": "map_text's own",
    "sql_builder/workbooks/hive.py _piece_shown": "map_text's own",
    "sql_builder/workbooks/hive.py _sources_shown": "map_text's own",
}


def _names_read_by_each_definition(path: Path) -> tuple[dict[str, set[str]], set[str]]:
    """The names each top-level definition of `path` reads, and those its other lines read: its
    __all__ and, in an __init__.py, what it imports, which a user may."""
    by_name: dict[str, set[str]] = {}
    outside: set[str] = set()
    for node in TREES[path].body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if path.name == "__init__.py":
                outside |= {alias.name for alias in node.names}
            continue
        read, _ = _uses(ast.Module(body=[node], type_ignores=[]))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            by_name[node.name] = read
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = {target.id for target in targets if isinstance(target, ast.Name)}
            by_name.update(dict.fromkeys(names - READ_BY_NAME, read))
            if names & READ_BY_NAME:
                outside |= read
        else:
            outside |= read
    return by_name, outside


def _never_reached() -> set[str]:
    """Each definition of the Toolbox that nothing a user may call leads to, by the names read
    on the way, as "unchecked.py seed_copy"."""
    waiting: set[str] = set()
    definitions: dict[str, list[set[str]]] = {}
    places: dict[str, list[str]] = {}
    for path in sorted(TOOLBOX.rglob("*.py")):
        by_name, outside = _names_read_by_each_definition(path)
        waiting |= outside
        for name, read in by_name.items():
            definitions.setdefault(name, []).append(read)
            places.setdefault(name, []).append(path.relative_to(TOOLBOX).as_posix())
    reached: set[str] = set()
    while waiting:
        name = waiting.pop()
        reached.add(name)
        waiting |= set().union(*definitions.get(name, [])) - reached
    return {f"{place} {name}" for name in definitions if name not in reached
            and not name.startswith("__") for place in places[name]}


def test_the_toolbox_defines_nothing_a_user_never_reaches() -> None:
    """The test above counts a test's use of a name, and a name's use by another nothing
    reaches. This one doesn't: ticket 28 of the toolbox-9 build took out what only 8.x's shell
    read, some of which a test still read."""
    assert _never_reached() == set(READ_OUTSIDE_THE_TOOLBOX)


STEMS = {path.stem for path in TOOLBOX.rglob("*.py")}


def _toolbox_module_call(value: ast.AST) -> str | None:
    """The Toolbox file a toolbox_module("tables") call names, or None."""
    if (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
            and value.func.id == "toolbox_module" and value.args
            and isinstance(value.args[0], ast.Constant) and value.args[0].value in STEMS):
        return value.args[0].value
    return None


def _bound(node: ast.AST) -> Iterator[tuple[str, str]]:
    """Each (name, Toolbox file) one import or assignment binds."""
    if isinstance(node, ast.ImportFrom):
        yield from ((alias.asname or alias.name, alias.name) for alias in node.names
                    if alias.name in STEMS)
    elif isinstance(node, ast.Import):
        for alias in node.names:
            last = alias.name.split(".")[-1]
            if alias.name.startswith("sqlglot_composer.") and last in STEMS:
                yield alias.asname or last, last
    elif isinstance(node, ast.Assign) and len(node.targets) == 1:
        target, value = node.targets[0], node.value
        pairs = (zip(target.elts, value.elts) if isinstance(target, ast.Tuple)
                 and isinstance(value, ast.Tuple) else [(target, value)])
        for name, call in pairs:
            stem = _toolbox_module_call(call)
            if isinstance(name, ast.Name) and stem:
                yield name.id, stem


def _module_aliases(tree: ast.Module) -> dict[str, set[str]]:
    """Each name a file binds to Toolbox files, such as `lineage`, `tables =
    toolbox_module("tables")`, or `module` in `for module in (lineage, project)`, to their
    file names."""
    aliases: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        for name, stem in _bound(node):
            aliases[name] = {stem}
    for node in ast.walk(tree):
        if (isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                and isinstance(node.iter, (ast.Tuple, ast.List))
                and all(isinstance(item, ast.Name) and item.id in aliases
                        for item in node.iter.elts)):
            aliases[node.target.id] = set().union(*(aliases[item.id]
                                                    for item in node.iter.elts))
    return aliases


PRIVATE = {(path.stem, name) for path in TOOLBOX.rglob("*.py") for name in _definitions(path)
           if name.startswith("_") and not name.endswith("__")}
# Each private constant only one Toolbox file defines, with that file.
UNIQUE_CONSTANTS = {name: owner for owner, name in PRIVATE if PRIVATE_CONSTANT.fullmatch(name)
                    and [other for other, same in PRIVATE if same == name] == [owner]}


def _reached(node: ast.AST, aliases: dict[str, set[str]]) -> Iterator[tuple[str, object]]:
    """Each (Toolbox file, name) one node reaches."""
    if isinstance(node, ast.ImportFrom) and node.module:
        yield from ((node.module.split(".")[-1], alias.name) for alias in node.names)
    elif isinstance(node, ast.Attribute):
        if isinstance(node.value, ast.Name) and node.value.id in aliases:
            yield from ((owner, node.attr) for owner in aliases[node.value.id])
        elif node.attr in UNIQUE_CONSTANTS:
            # A private constant, however the file came by its module, such as engine._LOWEST.
            # A private function's name may be an object's attribute too, such as t._name.
            yield UNIQUE_CONSTANTS[node.attr], node.attr
    elif (isinstance(node, ast.Call) and len(node.args) >= 2
          and isinstance(node.args[0], ast.Name) and node.args[0].id in aliases
          and isinstance(node.args[1], ast.Constant)):
        # mock.patch.object(unchecked, "now", ...), monkeypatch.setattr(...)
        yield from ((owner, node.args[1].value) for owner in aliases[node.args[0].id])


def _private_reaches() -> set[tuple[str, str, str]]:
    """Each private name of a Toolbox file another file reaches, as (owner, name, reacher)."""
    reaches = set()
    for path, tree in TREES.items():
        aliases = _module_aliases(tree)
        found = {pair for node in ast.walk(tree) for pair in _reached(node, aliases)}
        reaches |= {(owner, name, path.relative_to(ROOT).as_posix())
                    for owner, name in found & PRIVATE
                    if not (path.is_relative_to(TOOLBOX) and path.stem == owner)}
    return reaches


def test_a_private_name_is_reached_from_another_file_only_where_listed() -> None:
    reached = {(owner, name) for owner, name, _ in _private_reaches()}
    assert reached - set(PRIVATE_SEAMS) == set(), "reached and not listed"
    assert set(PRIVATE_SEAMS) - reached == set(), "listed and no longer reached"


def _calls() -> dict[str, tuple[set[str], int]]:
    """For each name called anywhere, in code or a doctest example, the keywords its calls pass
    and the most arguments one passes by position."""
    calls: dict[str, tuple[set[str], int]] = {}
    for tree in [*TREES.values(), *EXAMPLE_TREES]:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
            keywords, most = calls.get(name, (set(), 0))
            keywords |= {keyword.arg for keyword in node.keywords if keyword.arg}
            many = any(isinstance(arg, ast.Starred) for arg in node.args)
            calls[name] = keywords, max(most, 10**6 if many else len(node.args))
    return calls


def _public_functions() -> Iterator[tuple[str, Callable[..., object]]]:
    for module, prefix in ((sqlglot_composer, ""), (admin, "admin."), (project, "project.")):
        for name in module.__all__:
            value = getattr(module, name)
            if inspect.isfunction(value) or value is sqlglot_composer.Table:
                yield prefix + name, value


def _untested_keywords() -> set[tuple[str, str]]:
    """Each argument with a default, of a public function, that no call anywhere passes."""
    calls, untested = _calls(), set()
    for shown, function in _public_functions():
        keywords, most = calls.get(shown.split(".")[-1], (set(), 0))
        for index, parameter in enumerate(inspect.signature(function).parameters.values()):
            optional = parameter.default is not inspect.Parameter.empty
            by_position = (parameter.kind is not inspect.Parameter.KEYWORD_ONLY
                           and index < most)
            if optional and parameter.name not in keywords and not by_position:
                untested.add((shown, parameter.name))
    return untested


def test_every_keyword_of_a_public_function_is_passed_somewhere() -> None:
    assert _untested_keywords() == UNTESTED_KEYWORDS
