"""Read an 8.13 table's Python as text for the Upgrade to 9.

A Table notebook is never run. Its logic and the definitions it uses keep their original
source. Only imports, the table constructor and the Decisions need to change.
"""

from __future__ import annotations

import ast
import io
import keyword
import symtable
import tokenize
from pathlib import Path
from typing import NoReturn

from . import decisions, project_files
from .core.refusals import refuse
from .core.shared import split_table_name
from .notebooks import LOGIC, first_line, read_cells


def _stop_table_upgrade(file: str, problem: str) -> NoReturn:
    refuse(what=f"project.upgrade() cannot update {file}. {problem}",
           why="The Upgrade needs to find each table and its imports without running "
           "your files.",
           fix="Check the named file and its imports, then run the Upgrade again.",
           error=ValueError)


def _upgrade_tree(text: str, file: str) -> ast.Module:
    try:
        return ast.parse(text)
    except SyntaxError as error:
        _stop_table_upgrade(file, f"Python stopped at line {error.lineno}. {error.msg}.")


def one_assignment(node: ast.AST) -> tuple[str, ast.expr] | None:
    if (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)):
        return node.targets[0].id, node.value
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
        return node.target.id, node.value
    return None


def _checked_table_name(variable: str, call: ast.Call, path: Path) -> str:
    arguments = [given.value for given in call.keywords if given.arg == "name"]
    if call.args:
        arguments.append(call.args[0])
    if len(arguments) != 1 or not isinstance(arguments[0], ast.Constant):
        _stop_table_upgrade(path.name, 'Write the name out, as in Table("ops.jobs", ...).')
    name = arguments[0].value
    if not isinstance(name, str) or project_files.table_stem(name) != path.stem:
        _stop_table_upgrade(path.name, "The table's name and the file's name differ. "
                            "Use two underscores in place of the dot. For example, "
                            'Table("ops.jobs", ...) belongs in references/ops__jobs.py.')
    database, table = split_table_name(name)
    for part in (database, table):
        if not part.isidentifier() or keyword.iskeyword(part) or part == "__init__":
            _stop_table_upgrade(path.name, f"Python cannot import {name} as a table.")
    if table != variable:
        _stop_table_upgrade(path.name, f"Write {table} = Table(...) for {name}.")
    return name


def _reference_name(text: str, path: Path) -> str:
    """Read the name from Table(...). Splitting the file at __ can split a Database's name."""
    names = []
    for node in _upgrade_tree(text, path.name).body:
        assigned = one_assignment(node)
        if not assigned:
            continue
        variable, call = assigned
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
            continue
        if call.func.id != "Table":
            continue
        name = _checked_table_name(variable, call, path)
        names.append(name)
    if len(names) != 1:
        _stop_table_upgrade(path.name, "The file needs one Table(...) assignment.")
    return names[0]


def reference_names(root: Path) -> dict[str, str]:
    """Each reference's module stem and the full table name it holds."""
    names = {}
    for path in project_files.table_references(root):
        if "__" in path.stem:
            names[path.stem] = _reference_name(path.read_text(encoding="utf-8-sig"), path)
    for notebook in (root / "tables").glob("*__*/*.ipynb"):
        if notebook.parent.name == notebook.stem and notebook.stem not in names:
            _stop_table_upgrade(notebook.name, "Its Table reference is missing.")
    return names


def _globals_read(scope: symtable.SymbolTable) -> set[str]:
    """Global reads, including a helper a nested function uses, excluding its local names."""
    names = {symbol.get_name() for symbol in scope.get_symbols()
             if symbol.is_global() and symbol.is_referenced()}
    for child in scope.get_children():
        names.update(_globals_read(child))
    return names


def _bound_names(node: ast.stmt) -> set[str]:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return {alias.asname or alias.name.split(".")[0] for alias in node.names}
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        return {item.id for item in ast.walk(node)
                if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}
    return set()


def binding_name(node: ast.AST) -> str | None:
    """The name given a meaning here, including parameters, imports and loop variables."""
    if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
        return node.id
    if isinstance(node, ast.arg):
        return node.arg
    if isinstance(node, ast.alias):
        return node.asname or node.name.split(".")[0]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                         ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
        return node.name
    if isinstance(node, ast.MatchMapping):
        return node.rest
    return None


def names_in_use(tree: ast.Module) -> set[str]:
    """Keep new imports distinct from names in every scope, even inside a comprehension."""
    taken = set()
    for node in ast.walk(tree):
        name = node.id if isinstance(node, ast.Name) else binding_name(node)
        if name:
            taken.add(name)
    return taken


def _possible_changes(statement: ast.stmt) -> set[str]:
    """A skipped statement may change a name, a value in a list or a method's receiver."""
    changed = set()
    for node in ast.walk(statement):
        if isinstance(node, (ast.Name, ast.Subscript, ast.Attribute)):
            if isinstance(node.ctx, ast.Load):
                continue
            target = node
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            target = node.func.value
        else:
            continue
        while isinstance(target, (ast.Subscript, ast.Attribute)):
            target = target.value
        if isinstance(target, ast.Name):
            changed.add(target.id)
    return changed


def _other_definitions(text: str, *, later: bool) -> list[tuple[set[str], str | None]]:
    """Definitions, or None where copying a definition alone could give the wrong value."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    definitions = []
    lines = text.splitlines(keepends=True)
    for node in tree.body:
        names = _bound_names(node)
        if not names:
            if not later:
                definitions.append((_possible_changes(node), None))
            continue
        # A function can call a function defined later. A trial assignment after the
        # logic must never move up to where it would run on import.
        if later and isinstance(node, (ast.Assign, ast.AnnAssign, ast.ClassDef)):
            definitions.append((names, None))
            continue
        first = node.lineno
        if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and node.decorator_list):
            first = node.decorator_list[0].lineno
        source = "".join(lines[first - 1:node.end_lineno]).rstrip()
        if len(ast.parse(source).body) > 1:
            source = ast.get_source_segment(text, node)
        definitions.append((names, source))
    return definitions


def _needed_helpers(logic: str, before: list[str], after: list[str], file: str) -> str:
    """Follow the logic's reads back through other definitions, in notebook order."""
    scope = symtable.symtable(logic, file, "exec")
    defined = {item.get_name() for item in scope.get_symbols()
               if item.is_assigned() or item.is_imported()}
    needed = _globals_read(scope) - defined
    definitions = []
    available = set()
    for text in before:
        for names, source in _other_definitions(text, later=False):
            definitions.append((names, source))
            available.update(names)
    for text in after:
        for names, source in _other_definitions(text, later=True):
            if not names & available:
                definitions.append((names, source))
    chosen = {}
    carried = set()
    while needed:
        more = set()
        for number, (names, source) in enumerate(definitions):
            if number in chosen or not names & needed:
                continue
            if source is None or names & carried:
                helper = sorted(names & needed)[0]
                _stop_table_upgrade(file, f"The logic uses {helper}. Give {helper} its final "
                                    "value in one definition before the # logic cell.")
            chosen[number] = source
            carried.update(names)
            more.update(_globals_read(symtable.symtable(source, file, "exec")))
        needed = more - defined
    return "\n\n".join(chosen[number] for number in sorted(chosen))


def notebook_logic(notebook: Path) -> str:
    """The logic and the definitions it takes from other cells, without running any of them."""
    cells = [text for kind, text in read_cells(notebook) if kind == "code"]
    logic = [text for text in cells if first_line(text) == LOGIC]
    if len(logic) != 1:
        _stop_table_upgrade(notebook.name, "It needs one code cell starting with # logic.")
    _upgrade_tree(logic[0], notebook.name)
    index = cells.index(logic[0])
    helpers = _needed_helpers(logic[0], cells[:index], cells[index + 1:], notebook.name)
    code = logic[0].strip().removeprefix(LOGIC).lstrip("\n")
    code = code.removeprefix("# 2. The logic: imports, the rows it reads, and functions only\n")
    return f"{helpers}\n\n{code}" if helpers else code


def _script_tag_decisions(tags: ast.expr, text: str, taken: set[str], file: str) -> str:
    """Give each old TAGS entry a Decision. Keep its lookup in the user's logic unchanged."""
    from . import project_9  # project_9 imports upgrades

    taken = taken.copy()
    if not isinstance(tags, ast.Dict):
        _stop_table_upgrade(file, "Write TAGS as a dictionary with a line for each Script tag.")
    lines = [
        "# Answer each Script tag on its line above TAGS. Replace None with a fixed value",
        "# or a Run value such as run_value(period_end). Here run_value keeps the function",
        "# so the Toolbox can call it on each Run day when it builds the Statement.",
        "from sqlglot_composer.tables_9 import script_tag_answers",
        "from sqlglot_composer.tables_9 import script_tag_function as run_value",
        "",
    ]
    entries = []
    for number, (key, value) in enumerate(zip(tags.keys, tags.values), 1):
        if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            _stop_table_upgrade(file, "Write each Script tag's name in quotes.")
        name = key.value
        decision = project_9.script_tag_decision(name, number, taken)
        taken.add(decision)
        answer = ast.get_source_segment(text, value)
        if isinstance(value, (ast.Name, ast.Attribute, ast.Lambda)):
            answer = f"run_value({answer})"
        if isinstance(value, ast.Constant) and value.value in (None, f'<PARM="{name}"/>'):
            tag = project_9.decision_tag(name)
            answer = f"None  {project_9.OPEN_DECISION} Script tag {tag}"
        lines.append(f"{decision} = {answer}")
        entries.append((name, decision))
    return "\n".join([*lines, "", *project_9.script_tag_answer_lines(entries), "",
                      "# This second import restores the usual run_value for the logic below.",
                      "from sqlglot_composer import run_value"])


def edited_python(text: str, edits: dict[ast.stmt | ast.expr, str],
                  before: dict[int, list[str]] | None = None) -> str:
    """Replace only the named pieces. Python gives line offsets in UTF-8 bytes."""
    data = text.encode("utf-8")
    offsets = [0]
    for line in data.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    changes = []
    newline = "\r\n" if b"\r\n" in data else "\n"
    for number, lines in (before or {}).items():
        position = offsets[number - 1]
        changes.append((position, position, (newline.join(lines) + newline).encode("utf-8")))
    for node, replacement in edits.items():
        start = offsets[node.lineno - 1] + node.col_offset
        end = offsets[node.end_lineno - 1] + node.end_col_offset
        # Drop a removed line's old directions too, keeping any other statement.
        if not replacement:
            prefix = data[offsets[node.lineno - 1]:start].strip()
            rest = data[end:offsets[node.end_lineno]].strip()
            if not prefix and (not rest or rest.startswith(b"#")):
                start = offsets[node.lineno - 1]
                end = offsets[node.end_lineno]
        changes.append((start, end, replacement.replace("\n", newline).encode("utf-8")))
    for start, end, replacement in sorted(changes, reverse=True):
        data = data[:start] + replacement + data[end:]
    return data.decode("utf-8")


def _table_import(name: str, alias: ast.alias, own: str) -> str:
    """A table or Alias imported directly, or already defined in its own file."""
    if name == own:
        if alias.asname:
            return f"{alias.asname} = {alias.name}"
        return ""
    return f"from tables.{name} import {ast.unparse(alias)}"


def _check_module_uses(tree: ast.Module, local: str, file: str) -> None:
    """Only rewrite a module's attributes when the name has a single meaning."""
    root = local.split(".")[0]
    for node in ast.walk(tree):
        if not isinstance(node, ast.alias) and binding_name(node) == root:
            _stop_table_upgrade(file, f"{root} names both an import and a local value. "
                                "Give the import a different name with as.")


def _check_database_reads(tree: ast.Module, local: str, file: str) -> None:
    """Removing a Database import is safe only if every read names a table directly."""
    bases = {node.value for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for node in ast.walk(tree):
        if node in bases or not isinstance(node, (ast.Name, ast.Attribute)):
            continue
        if ast.unparse(node) in (local, local.split(".")[0]):
            _stop_table_upgrade(file, f"Line {node.lineno} uses the Database {local} without "
                                "a table name. Give the table name after a dot. For a table "
                                f"called jobs, write {local}.jobs.")


def reserve_import_name(preferred: str, fallback: str, taken: set[str]) -> str:
    """Choose a name that stays free even inside the user's functions."""
    alias = preferred if preferred not in taken else fallback
    while alias in taken:
        alias += "_"
    taken.add(alias)
    return alias


def _rewrite_database_import(database: str, local: str, tree: ast.Module, names: dict[str, str],
                             own: str, edits: dict[ast.stmt | ast.expr, str], taken: set[str],
                             file: str) -> list[str]:
    """Replace a Database import and each use, as ops.jobs becomes jobs."""
    _check_module_uses(tree, local, file)
    _check_database_reads(tree, local, file)
    imports = []
    given = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute) or ast.unparse(node.value) != local:
            continue
        table = node.attr
        full = f"{database}.{table}"
        if full not in names.values():
            _stop_table_upgrade(file, f"There is no Table reference for {full}.")
        if full == own:
            edits[node] = table
            continue
        if full not in given:
            alias = reserve_import_name(table, f"{database}_{table}", taken)
            given[full] = alias
            line = f"from tables.{full} import {table}"
            if alias != table:
                line += f" as {alias}"
            imports.append(line)
        edits[node] = given[full]
    return imports


def reference_tree(text: str, file: str, root: Path) -> ast.Module:
    """Give a Database's star import the table names its __all__ actually exports."""
    tree = _upgrade_tree(text, file)
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.names[0].name != "*":
            continue
        if not node.module or not node.module.startswith("references."):
            continue
        database = node.module.removeprefix("references.")
        path = root / project_files.REFERENCE.shown(database)
        if not path.is_file() or not project_files.is_database_module(path):
            continue
        module = _upgrade_tree(path.read_text(encoding="utf-8-sig"), path.name)
        for statement in module.body:
            assignment = one_assignment(statement)
            if not assignment or assignment[0] != "__all__":
                continue
            exports = assignment[1]
            if not isinstance(exports, (ast.List, ast.Tuple)) or not exports.elts:
                continue
            if all(isinstance(item, ast.Constant) and isinstance(item.value, str)
                   for item in exports.elts):
                node.names = [ast.copy_location(ast.alias(name=item.value), node)
                              for item in exports.elts]
                break
        else:
            _stop_table_upgrade(file, f"Name each table you import from {node.module} "
                                "in place of the star.")
    return tree


def _from_reference(node: ast.ImportFrom, names: dict[str, str], own: str) -> list[str]:
    """Direct imports of tables and Aliases, keeping any local name after as."""
    stem = node.module.removeprefix("references.")
    lines = []
    for alias in node.names:
        name = names.get(stem, f"{stem}.{alias.name}")
        if name not in names.values():
            _stop_table_upgrade(node.module, f"No Table reference names {name}.")
        line = _table_import(name, alias, own)
        if line:
            lines.append(line)
    return lines


def _rewrite_module_import(tree: ast.Module, alias: ast.alias, name: str, own: str,
                           edits: dict[ast.stmt | ast.expr, str], taken: set[str]) -> list[str]:
    """An import of a whole Table reference, such as import references.ops__jobs as ref."""
    local = alias.asname or alias.name
    _check_module_uses(tree, local, own or name)
    stem = local.removeprefix("references.")
    if name == own:
        for use in ast.walk(tree):
            if isinstance(use, ast.Attribute) and ast.unparse(use.value) == local:
                edits[use] = use.attr
        return []
    if local != stem:
        stem = reserve_import_name(stem, stem, taken)
        for use in ast.walk(tree):
            if isinstance(use, ast.Attribute) and ast.unparse(use) == local:
                edits[use] = stem
    return [f"import tables.{name} as {stem}"]


def rewrite_reference_imports(tree: ast.Module, names: dict[str, str], file: str,
                               taken: set[str], own: str = ""
                               ) -> dict[ast.stmt | ast.expr, str]:
    """Edits for Table reference imports in a Building block or a table's code."""
    edits: dict[ast.stmt | ast.expr, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        join = "\n" + " " * node.col_offset
        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.startswith("references."):
                edits[node] = join.join(_from_reference(node, names, own))
                continue
            if node.module != "references":
                continue
        elif not any(alias.name.startswith("references.") for alias in node.names):
            continue
        lines = []
        for alias in node.names:
            if isinstance(node, ast.Import) and not alias.name.startswith("references."):
                lines.append(f"import {ast.unparse(alias)}")
                continue
            stem = alias.name.removeprefix("references.")
            if stem in names:
                lines += _rewrite_module_import(tree, alias, names[stem], own, edits, taken)
            else:
                local = alias.asname or alias.name
                lines += _rewrite_database_import(stem, local, tree, names, own, edits,
                                                  taken, file)
        edits[node] = join.join(lines)
    return edits


def _current_comments(text: str, name: str) -> str:
    """Remove only generated directions, never a line inside the user's strings."""
    from .upgrades import WRITE_COMMENT_8_10

    blocks = (decisions.KIND_COMMENT, decisions.WRITE_COMMENT, WRITE_COMMENT_8_10,
              decisions.SEED_COMMENT, decisions.NAME_COMMENT, decisions.SOURCES_COMMENT,
              decisions.VERSION_COMMENT, decisions.PIVOT_FILTERS_COMMENT,
              decisions.COLUMN_NAMES_COMMENT)
    old = f"from references.{project_files.table_stem(name)} import "
    lines = text.split("\n")
    if (lines[0].startswith("# A prod copy project.promote made of references/")
            and lines[1:2] == ["# location= and SEED are the lines yours to change here."]):
        del lines[:2]
    omitted = set()
    for token in tokenize.generate_tokens(io.StringIO("\n".join(lines)).readline):
        if token.type != tokenize.COMMENT:
            continue
        index = token.start[0] - 1
        if lines[index] == ("# each table it reads, such as: "
                            "from references.ops__job_runs import job_runs"):
            omitted.add(index)
        if lines[index].startswith(("# Import one beside", "#     from references.")):
            lines[index] = lines[index].replace(old, f"from tables.{name} import ")
        for block in blocks:
            if tuple(lines[index:index + len(block)]) == tuple(block):
                omitted.update(range(index, index + len(block)))
    return "\n".join(line for i, line in enumerate(lines) if i not in omitted)


def _table_edits(tree: ast.Module, text: str, saved: bool, taken: set[str],
                 name: str) -> dict[ast.stmt | ast.expr, str]:
    """Change the table's class, remove SEED and expose the Script tag Decisions."""
    edits: dict[ast.stmt | ast.expr, str] = {}
    constructor = "SavedTable" if saved else "Table"
    tags = False
    changed_import = False
    for node in tree.body:
        if (not changed_import and isinstance(node, ast.ImportFrom)
                and node.module == "sqlglot_composer"
                and any(alias.name == "Table" for alias in node.names)):
            changed_import = True
            kept = [ast.unparse(alias) for alias in node.names if alias.name != "Table"]
            edits[node] = f"from sqlglot_composer.tables_9 import {constructor}"
            if kept:
                edits[node] += f"\nfrom sqlglot_composer import {', '.join(kept)}"
        assignment = one_assignment(node)
        if not assignment:
            continue
        target, value = assignment
        if target == "SEED":
            edits[node] = ""
        elif target == "TAGS":
            if tags:
                _stop_table_upgrade(name, "There are two TAGS assignments.")
            edits[node] = _script_tag_decisions(value, text, taken, name)
            tags = True
        elif (target == split_table_name(name)[1] and isinstance(value, ast.Call)
              and isinstance(value.func, ast.Name) and value.func.id == "Table"):
            edits[value.func] = constructor
    return edits


def _imports_first(text: str, name: str) -> str:
    """Put the imports together after the description. Keep the logic's lines as written."""
    tree = _upgrade_tree(text, name)
    table = split_table_name(name)[1]
    lines = text.split("\n")
    imports = []
    futures = []
    moved = set()
    for node in tree.body:
        if not isinstance(node, (ast.ImportFrom, ast.Import)):
            continue
        if table in _bound_names(node):
            _stop_table_upgrade(name, f"An import uses {table}, the table's own name. "
                                "Give the import a different name with as.")
        if any((alias.asname or alias.name) == "run_value" for alias in node.names):
            continue
        source = "\n".join(lines[node.lineno - 1:node.end_lineno])
        if len(ast.parse(source).body) != 1:
            _stop_table_upgrade(name, "Put each import on its own line.")
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            futures.append(source)
        else:
            imports.append(source)
        moved.update(range(node.lineno - 1, node.end_lineno))
    end = tree.body[0].end_lineno if ast.get_docstring(tree) is not None else 0
    description = "\n".join(lines[:end])
    body = "\n".join(line for i, line in enumerate(lines) if i >= end and i not in moved)
    ordered = dict.fromkeys([*futures, *imports])
    parts = [description, "\n".join(ordered), body.strip()]
    return "\n\n".join(filter(None, parts)) + "\n"


def table_text(reference: str, logic: str, name: str, names: dict[str, str],
               root: Path) -> str:
    """The file with the description, imports, Table or SavedTable, Decisions and logic."""
    text = reference.rstrip() + "\n\n" + logic
    _upgrade_tree(text, name)
    text = _current_comments(text, name)
    tree = reference_tree(text, name, root)
    taken = names_in_use(tree)
    edits = rewrite_reference_imports(tree, names, name, taken, own=name)
    text = edited_python(text, edits)
    edits = _table_edits(_upgrade_tree(text, name), text, bool(logic), taken, name)
    written = _imports_first(edited_python(text, edits), name)
    _upgrade_tree(written, name)
    return written


def block_text(text: str, names: dict[str, str], relative: str, root: Path) -> str:
    """A Building block's imports and any Database names it used to read a table."""
    if "references" not in text:
        return text
    tree = reference_tree(text, relative, root)
    taken = names_in_use(tree)
    written = edited_python(text, rewrite_reference_imports(tree, names, relative, taken))
    _upgrade_tree(written, relative)
    return written


def _top_level_imports(text: str, module: str) -> list[str]:
    """Both from building_blocks.x import f and from building_blocks import x load x."""
    imports = []
    for node in _upgrade_tree(text, module).body:
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                package = module.split(".")[:-node.level]
                base = ".".join([*package, base]).rstrip(".")
            imports.append(base)
            imports.extend(f"{base}.{alias.name}" for alias in node.names)
    return imports


def check_table_imports(planned: dict[str, str]) -> None:
    """A Building block that imported a Table reference now also imports its logic.
    Stop if those imports lead back to the table, even through another Building block."""
    files = {}
    for relative, text in planned.items():
        module = ".".join(Path(relative).with_suffix("").parts)
        files[module] = text
    imports = {}
    for table in files:
        if not table.startswith("tables."):
            continue
        pending = [[table]]
        visited = set()
        while pending:
            path = pending.pop()
            module = path[-1]
            if module in visited:
                continue
            visited.add(module)
            if module not in imports:
                imports[module] = _top_level_imports(files[module], module)
            for dependency in imports[module]:
                if dependency == table:
                    chain = " imports ".join([*path, table])
                    _stop_table_upgrade(table, f"The imports form a loop. {chain}. Move one "
                                        "of these imports inside the function that uses it.")
                if dependency in files:
                    pending.append([*path, dependency])
