"""Carry Scheduled run code into 9 in place, without running any cell.

The cells of one notebook share names. Read imports over the whole notebook, but
make each edit in its own cell, at the source positions Python gives.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple, NoReturn

from . import upgrade_tables, upgrades
from .core.refusals import refuse
from .project_files import SCHEDULED_RUN


LOOP_MARK = ("Keep Build and Run without a Days cell, or switch to the loop in "
             "admin/templates/scheduled_run.py.")


class _RunCode(NamedTuple):
    number: int | None
    text: str
    tree: ast.Module
    file: str


_LOAD_FIX = 'Give the table name in quotes, as in project.load("mart.team_days").'


def _stop_run_upgrade(file: str, problem: str, fix: str) -> NoReturn:
    refuse(what=f"project.upgrade() cannot update {file}. {problem}",
           why="The Upgrade needs to find each table and import its file without running "
           "the Scheduled run.",
           fix=f"{fix} Then run the Upgrade again.",
           error=ValueError)


def _loaded_table(call: ast.Call, names: dict[str, str], file: str) -> str:
    arguments = list(call.args)
    for keyword in call.keywords:
        if keyword.arg != "name":
            _stop_run_upgrade(file, f"Check {ast.unparse(call)}.", _LOAD_FIX)
        arguments.append(keyword.value)
    if (len(arguments) != 1 or not isinstance(arguments[0], ast.Constant)
            or not isinstance(arguments[0].value, str)):
        _stop_run_upgrade(file, "The call needs a fixed table name.", _LOAD_FIX)
    name = arguments[0].value
    if name not in names.values():
        _stop_run_upgrade(file, f"No Table reference names {name}.",
                          "Look in references/ for the Table reference. Use the name "
                          'from Table(...), as in project.load("ops.jobs") for '
                          "references/ops__jobs.py.")
    return name


def _method_of(name: str, owners: set[str], method: str) -> bool:
    owner, dot, called = name.rpartition(".")
    return dot == "." and owner in owners and called == method


class _RunImports:
    """The Project and table modules a Scheduled run uses, under the names it gives them."""

    def __init__(self, cells: list[_RunCode], file: str, names: dict[str, str]) -> None:
        tree = ast.Module(body=[], type_ignores=[])
        self.files: dict[ast.AST, str] = {}
        for cell in cells:
            tree.body.extend(cell.tree.body)
            self.files.update(dict.fromkeys(ast.walk(cell.tree), cell.file))
        self.names = names
        self.taken = upgrade_tables.names_in_use(tree)
        self.edits = upgrade_tables.rewrite_reference_imports(tree, names, file, self.taken)
        self.project_names: set[str] = set()
        self.load_names: set[str] = set()
        self.build_run_names: set[str] = set()
        self.built_run_names: set[str] = set()
        self.modules: dict[str, str] = {}
        self.constructor = upgrade_tables.reserve_import_name("Project", "RunProject",
                                                              self.taken)
        self._rewrite_imports(tree)
        self._follow_aliases(tree)
        self._check_bindings(tree)
        self._check_load_uses(tree)
        self.result_helper = upgrade_tables.reserve_import_name(
            "with_result_names", "with_run_result_names", self.taken)

    def _location(self, node: ast.AST) -> str:
        return f"{self.files[node]}, line {node.lineno}"

    def _check_bindings(self, tree: ast.Module) -> None:
        """A replacement by name alone is unsafe if a parameter or alias reuses it."""
        changed = {name.split(".")[0] for name in self.project_names}
        changed.update(self.load_names)
        # An import gives its names their meaning. Any other binding has one of its own.
        imported = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                meanings = upgrade_tables.import_meanings(node)
                for alias in node.names:
                    local = upgrade_tables.binding_name(alias)
                    imported[alias] = meanings.get(local)
        seen: dict[str, str | None] = {}
        for node in ast.walk(tree):
            name = upgrade_tables.binding_name(node)
            if name not in changed:
                continue
            meaning = imported.get(node)
            if name in seen and (meaning is None or meaning != seen[name]):
                _stop_run_upgrade(self._location(node), f"{name} has two meanings.",
                                  "Give the Project or load a different name with as, "
                                  "or rename the local value.")
            seen[name] = meaning

    def _add_project_setup(self, local: str) -> list[str]:
        """Keep the old module's local name for the Project in the run's folder."""
        self.project_names.add(local)
        line = "from sqlglot_composer import Project"
        if self.constructor != "Project":
            line += f" as {self.constructor}"
        return [line, f'{local} = {self.constructor}("../..")']

    def _rewrite_imported_calls(self, node: ast.ImportFrom) -> list[str]:
        lines = []
        for alias in node.names:
            local = alias.asname or alias.name
            if alias.name == "load":
                self.load_names.add(local)
            elif alias.name == "build_run":
                self.build_run_names.add(local)
                project = upgrade_tables.reserve_import_name("project", "run_project",
                                                             self.taken)
                lines += self._add_project_setup(project)
                lines.append(f"{local} = {project}.build_run")
            else:
                _stop_run_upgrade(self._location(node),
                                  f"The Upgrade cannot replace the import of {alias.name} "
                                  "from sqlglot_composer.project.",
                                  "Import only load or build_run from that module. "
                                  "For Project methods, write `from sqlglot_composer import "
                                  "project` and use calls such as project.check(). The Upgrade "
                                  "creates the Project for you. Move other calls such as "
                                  "start() out of the Scheduled run.")
        return lines

    def _rewrite_imports(self, tree: ast.Module) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "sqlglot_composer.project":
                lines = self._rewrite_imported_calls(node)
            elif isinstance(node, ast.ImportFrom) and node.module == "sqlglot_composer":
                lines = self._rewrite_from_toolbox(node)
                if not lines:
                    continue
            elif isinstance(node, ast.Import):
                lines = self._rewrite_run_import(node, tree)
                if not lines:
                    continue
            else:
                continue
            if node in self.edits:
                _stop_run_upgrade(self._location(node),
                                  "One import brings in both the Project and Table references.",
                                  "Put those imports on separate lines.")
            self.edits[node] = ("\n" + " " * node.col_offset).join(lines)

    def _rewrite_from_toolbox(self, node: ast.ImportFrom) -> list[str]:
        projects = [alias for alias in node.names if alias.name == "project"]
        if not projects:
            return []
        kept = [ast.unparse(alias) for alias in node.names if alias.name != "project"]
        lines = []
        if kept:
            lines.append("from sqlglot_composer import " + ", ".join(kept))
        for alias in projects:
            local = alias.asname or alias.name
            lines += self._add_project_setup(local)
        return lines

    def _rewrite_run_import(self, node: ast.Import, tree: ast.Module) -> list[str]:
        lines = []
        setup = []
        for alias in node.names:
            if alias.name == "sqlglot_composer.project" and alias.asname:
                setup += self._add_project_setup(alias.asname)
                continue
            if alias.name == "sqlglot_composer.project":
                lines.append("import sqlglot_composer")
            else:
                lines.append(f"import {ast.unparse(alias)}")
            if alias.name in ("sqlglot_composer", "sqlglot_composer.project"):
                local = alias.asname or "sqlglot_composer"
                uses = [item for item in ast.walk(tree) if isinstance(item, ast.Attribute)
                        and ast.unparse(item) == f"{local}.project"]
                if uses:
                    project = upgrade_tables.reserve_import_name("project", "run_project",
                                                                 self.taken)
                    setup += self._add_project_setup(project)
                    self.project_names.add(f"{local}.project")
                    self.edits.update(dict.fromkeys(uses, project))
        return lines + setup if setup else []

    def _follow_aliases(self, tree: ast.Module) -> None:
        """A run may name the Project or either call before it uses them."""
        for node in ast.walk(tree):
            assignment = upgrade_tables.one_assignment(node)
            if not assignment:
                continue
            target, value = assignment
            if isinstance(value, ast.Call) and self.is_build(ast.unparse(value.func)):
                self.built_run_names.add(target)
                continue
            source = ast.unparse(value)
            if source in self.project_names:
                self.project_names.add(target)
            elif self._is_load(source):
                self.load_names.add(target)
                self.edits[node] = ""
                if isinstance(value, ast.Attribute):
                    self.edits.pop(value.value, None)
            elif self.is_build(source):
                self.build_run_names.add(target)

    def _check_load_uses(self, tree: ast.Module) -> None:
        """Every load must name a table in a call, possibly through a simple alias."""
        calls = {node.func for node in ast.walk(tree) if isinstance(node, ast.Call)}
        aliases = set()
        for edited in self.edits:
            assignment = upgrade_tables.one_assignment(edited)
            if assignment:
                aliases.add(assignment[1])
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Name, ast.Attribute)):
                continue
            if not isinstance(node.ctx, ast.Load):
                continue
            if node not in calls and node not in aliases and self._is_load(ast.unparse(node)):
                _stop_run_upgrade(self._location(node),
                                  f"{ast.unparse(node)} is passed without a table name.",
                                  _LOAD_FIX)

    def _is_load(self, name: str) -> bool:
        return name in self.load_names or _method_of(name, self.project_names, "load")

    def is_build(self, name: str) -> bool:
        return name in self.build_run_names or _method_of(name, self.project_names, "build_run")

    def _add_table_import(self, table: str, lines: list[str]) -> None:
        if not self.modules:
            helper = "from sqlglot_composer import with_result_names"
            if self.result_helper != "with_result_names":
                helper += f" as {self.result_helper}"
            lines.append(helper)
        preferred = table.replace(".", "_")
        local = upgrade_tables.reserve_import_name(preferred, preferred, self.taken)
        lines.append(f"import tables.{table} as {local}")
        self.modules[table] = local

    def rewrite(self, code: _RunCode) -> str:
        """Import each module once before its first use, even in a nested expression."""
        before: dict[int, list[str]] = {}
        for statement in code.tree.body:
            for call in ast.walk(statement):
                if not isinstance(call, ast.Call) or not self._is_load(ast.unparse(call.func)):
                    continue
                table = _loaded_table(call, self.names, self._location(call))
                if table not in self.modules:
                    first = statement.lineno
                    decorated = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                    if isinstance(statement, decorated) and statement.decorator_list:
                        first = statement.decorator_list[0].lineno
                    self._add_table_import(table, before.setdefault(first, []))
                self.edits[call] = f"{self.result_helper}({self.modules[table]})"
                if isinstance(call.func, ast.Attribute):
                    self.edits.pop(call.func.value, None)
        edits = {node: self.edits[node] for node in ast.walk(code.tree) if node in self.edits}
        return upgrade_tables.edited_python(code.text, edits, before)


def _run_code(root: Path, path: Path, relative: str) -> list[_RunCode]:
    texts = [(number, text) for number, kind, text in upgrades.texts_of(path)
             if kind == "code"]
    # A helper or notebook of notes can be in any language. Look across cells:
    # a Project imported in Setup may first be used several cells later.
    words = ("sqlglot_composer", "references", "json")
    source = "\n".join(text for _, text in texts)
    if not any(word in source for word in words):
        return []
    cells = []
    for number, text in texts:
        file = relative if number is None else f"{relative}, cell {number}"
        if number is None:
            text = path.read_bytes().decode("utf-8-sig")
        source = upgrades.without_magics(text)
        if not source.strip():
            continue
        tree = upgrade_tables.reference_tree(source, file, root)
        cells.append(_RunCode(number, text, tree, file))
    return cells


def _mark_run_code(upgrade: upgrades.Upgrade, relative: str, number: int | None,
                   text: str, imports: _RunImports) -> None:
    from . import project  # project imports upgrades

    marks = []
    patch = upgrades.json_patch_line(text)
    if patch is not None:
        marks.append((patch, upgrades.JSON_DUMPS_PATCH_8_12))
    tree = ast.parse(upgrades.without_magics(text))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and ast.unparse(node.value) in imports.project_names
                and node.attr not in dir(project.Project) and node.attr != "root"):
            marks.append((node.lineno, upgrade_tables.missing_action_mark(node.attr)))
    if "# Loop:" not in text and LOOP_MARK not in text:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = ast.unparse(node.func)
                run = _method_of(name, imports.built_run_names, "run")
                if imports.is_build(name) or run:
                    marks.append((node.lineno, LOOP_MARK))
                    break
    for line, message in sorted(set(marks), reverse=True):
        upgrade.mark(relative, line, message, cell=number)


def rewrite_runs(upgrade: upgrades.Upgrade, names: dict[str, str]) -> None:
    """Keep every file in its original folder, including a run's Python helpers."""
    folder = upgrade.root / SCHEDULED_RUN.folder
    is_any_rewritten = False
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix not in (".ipynb", ".py"):
            continue
        relative = path.relative_to(upgrade.root).as_posix()
        cells = _run_code(upgrade.root, path, relative)
        imports = _RunImports(cells, relative, names)
        for cell in cells:
            written = imports.rewrite(cell)
            if written != cell.text:
                is_any_rewritten = True
                if cell.number is None:
                    source = written
                    if path.read_bytes().startswith(b"\xef\xbb\xbf"):
                        source = "\ufeff" + source
                    upgrade.rewrite(relative, source, newline="")
                else:
                    upgrade.rewrite_cells(relative, {cell.number: written},
                                          f"rewrote {relative}, cell {cell.number}")
            _mark_run_code(upgrade, relative, cell.number, written, imports)
    if is_any_rewritten:
        upgrade.changed.append(
            "left the comments and steps inside each Scheduled run as they were. They describe "
            "8.x. For 9, read admin/templates/scheduled_run.py, import a table with from "
            'tables.<db>.<table> import <table>, and leave START_FROM as "".')
