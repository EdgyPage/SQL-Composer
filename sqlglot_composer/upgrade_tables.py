"""Read an 8.13 table's Python as text for the Upgrade to 9.

A Table notebook is never run. Its logic and the definitions it uses keep their original
source. Only imports, the table constructor and the Decisions need to change.
"""

from __future__ import annotations

import ast
import io
import keyword
import re
import symtable
import tokenize
from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

from . import project_files
from .core.refusals import refuse
from .sql_builder.core.shared import split_table_name
from .notebooks import LOGIC, first_line, read_cells

# Each comment a Table reference of 8.13 holds above a Decision's lines, which the Upgrade to 9
# takes out.
COLUMN_NAMES_COMMENT = (
    "# Each column this table's Hive gives no name of its own, a Decision, keyed by the name",
    "# Hive gives it: _c0, _c1 and so on by its place in its SELECT, counted from 0, for a",
    "# calculation with no AS, such as SUM(r.duration_mins), or the _c name of the column it",
    '# reads, such as _c1 for c._c1. "_c1" is one its query gives, and "run_counts._c1" one',
    "# its CTE or sub-query run_counts gives, a name read only inside this table's Hive, which",
    '# may be the same as another CTE\'s. Answer "columns" in the decisions cell, such as',
    '# {"_c1": "total_mins"}, or {"_c1": "proposed"} to keep the name proposed. Once each is',
    "# answered, its name is written everywhere the table's logic gives or reads the column.",
)
NAME_COMMENT = (
    "# The name of this table, proposed for its final in the workbook. Answer \"name\" in the",
    '# decisions cell: "proposed" keeps it; a name of your own renames this table, and its',
    "# Total Row's table, if it has one, with it.",
)
SOURCES_COMMENT = (
    "# The database table each Table or range of the workbook it reads samples, proposed from",
    "# its name, which needn't be the one your warehouse gives it. Answer \"sources\" in the",
    '# decisions cell with the table it samples, in any database, such as {"ops.table1":',
    '# "ops.job_runs"}, or {"ops.table1": "proposed"} to keep it.',
)
PIVOT_FILTERS_COMMENT = (
    "# What the PivotTable this table was made from leaves out: each Pivot filter, by its",
    '# field, a Decision. Answer "pivot_filters" in the decisions cell: "keep" keeps the',
    '# selection as converted; "fold", "batch" or "tables" keeps every value instead, as its',
    "# checklist says.",
)
KIND_COMMENT = (
    '# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if',
    "# each write keeps the rows already there, adding rows or replacing some, such as one",
    "# day's Partition, so the table needs its past rows loaded first, its Seed. Answer",
    '# "kind" in the decisions cell: "proposed" accepts the kind proposed below.',
)
# A Decision 8.13 proposed nothing for, as in KIND = None  # TODO: nothing proposed: <why>. 9
# marks it # Decision:, so an answer closes it whatever its comment goes on to say.
NOTHING_PROPOSED = re.compile(
    r"(?P<name>[A-Z][A-Z0-9_]*) = None  # TODO: (?P<said>nothing proposed: (?P<why>.*))")
WRITE_START = "WRITE = "
WRITE_COMMENT = (
    '# How each write adds its rows: "append" adds every row it gives; "replace_partition"',
    '# replaces each Partition its rows land in; "new_rows" adds only the rows the table',
    "# doesn't hold yet, leaving out a row identical to one it holds; \"newest_version\"",
    "# keeps, for each Key, only the row with the highest Version column, which a VERSION line",
    '# names under it. The one proposed below is kept unless you answer "write" in the',
    "# decisions cell, which writes it into the Table notebook's write() too. A Rebuilt table",
    "# has none.",
)
VERSION_COMMENT = (
    "# The Version column of its Newest-version write: for each Key, each write keeps only the",
    '# row where this column is highest. To use another column, answer "version" in the',
    "# decisions cell.",
)
SEED_COMMENT = (
    "# The Seed: if this is a History table, the past rows loaded once, before its first",
    '# write. Answer "seed" in the decisions cell: {"months": 1} loads one month back from',
    "# the newest Partition, by the partition column whose every value is a date; or, by",
    "# partition column, a date: that day or later; any other value: that value alone; a range",
    '# {"from": ..., "to": ...}; or a list, those values alone; {} loads every Partition. A',
    "# Rebuilt table has no Seed.",
)


def _stop_table_upgrade(
        file: str, problem: str,
        why: str = "The Upgrade needs to find each table and its imports without running "
        "your files.",
        fix: str = "Check the named file and its imports") -> NoReturn:
    refuse(what=f"project.upgrade() cannot update {file}. {problem}",
           why=why, fix=f"{fix}, then run the Upgrade again.", error=ValueError)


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
    from . import project  # project imports upgrades

    taken = taken.copy()
    if not isinstance(tags, ast.Dict):
        _stop_table_upgrade(file, "Write TAGS as a dictionary with a line for each Script tag.")
    lines = [
        "# Answer each Script tag on its line above TAGS. Replace None with a fixed value",
        "# or a Run value such as run_value(period_end). Here run_value keeps the function",
        "# so the Toolbox can call it on each Run day when it builds the Statement.",
        "from sqlglot_composer import script_tag_answers",
        "from sqlglot_composer import script_tag_function as run_value",
        "",
    ]
    entries = []
    for number, (key, value) in enumerate(zip(tags.keys, tags.values), 1):
        if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            _stop_table_upgrade(file, "Write each Script tag's name in quotes.")
        name = key.value
        decision = project.script_tag_decision(name, number, taken)
        taken.add(decision)
        answer = ast.get_source_segment(text, value)
        if isinstance(value, (ast.Name, ast.Attribute, ast.Lambda)):
            answer = f"run_value({answer})"
        if isinstance(value, ast.Constant) and value.value in (None, f'<PARM="{name}"/>'):
            tag = project.decision_tag(name)
            answer = f"None  {project.OPEN_DECISION} Script tag {tag}"
        lines.append(f"{decision} = {answer}")
        entries.append((name, decision))
    return "\n".join([*lines, "", *project.script_tag_answer_lines(entries), "",
                      "# This second import restores the usual run_value for the logic below.",
                      "from sqlglot_composer import run_value"])


def edited_python(text: str, edits: dict[ast.stmt | ast.expr | ast.alias, str],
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


def _open_decision_line(nothing_proposed: re.Match[str]) -> str:
    """A Decision line 8.13 proposed nothing for, as convert writes one that waits: KIND and
    WRITE with the values each takes."""
    from . import project  # project imports upgrades

    name = nothing_proposed["name"]
    note = f"{project.OPEN_DECISION} {nothing_proposed['said']}"
    if name == "KIND":
        note = project.open_kind_note(nothing_proposed["why"].rstrip("."))
    if name == "WRITE":
        note = project.open_write_note()
    return f"{name} = None  {note}"


def _current_comments(text: str, name: str) -> str:
    """Remove only generated directions, and mark a Decision nothing was proposed for as 9
    does. Never change a line inside the user's strings."""
    from .upgrades import WRITE_COMMENT_8_10

    blocks = (KIND_COMMENT, WRITE_COMMENT, WRITE_COMMENT_8_10,
              SEED_COMMENT, NAME_COMMENT, SOURCES_COMMENT,
              VERSION_COMMENT, PIVOT_FILTERS_COMMENT,
              COLUMN_NAMES_COMMENT)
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
        nothing_proposed = NOTHING_PROPOSED.fullmatch(lines[index])
        if nothing_proposed:
            lines[index] = _open_decision_line(nothing_proposed)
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
                 name: str) -> dict[ast.stmt | ast.expr | ast.alias, str]:
    """Change the table's class, remove SEED and expose the Script tag Decisions."""
    edits: dict[ast.stmt | ast.expr | ast.alias, str] = {}
    constructor = "SavedTable" if saved else "Table"
    tags = False
    changed_import = False
    for node in tree.body:
        if (saved and not changed_import and isinstance(node, ast.ImportFrom)
                and node.module == "sqlglot_composer"):
            for alias in node.names:
                if alias.name == "Table":
                    local_name = f" as {alias.asname}" if alias.asname else ""
                    edits[alias] = f"SavedTable{local_name}"
                    # A later import of Table is the user's own logic's, such as for a hint.
                    changed_import = True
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


def _statements_run_on_import(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Each statement that runs on import, with those inside an if, try, for or with."""
    for statement in body:
        yield statement
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for field in ("body", "orelse", "finalbody"):
            yield from _statements_run_on_import(getattr(statement, field, []))
        for handler in getattr(statement, "handlers", []):
            yield from _statements_run_on_import(handler.body)


def import_meanings(node: ast.Import | ast.ImportFrom) -> dict[str, str]:
    """What each name an import gives stands for. The same import twice has one meaning."""
    meanings = {}
    for alias in node.names:
        if isinstance(node, ast.ImportFrom):
            source = f"{'.' * node.level}{node.module or ''}"
            meanings[alias.asname or alias.name] = f"{alias.name} from {source}"
        elif alias.asname:
            meanings[alias.asname] = f"module {alias.name}"
        else:
            top = alias.name.split(".")[0]
            meanings[top] = f"module {top}"
    return meanings


def _name_meanings(tree: ast.Module, name: str) -> dict[str, set[str]]:
    """What each top-level name stands for in the reference or the logic of the table `name`.
    An import from the table's own reference gives the name that reference defines."""
    database, table = split_table_name(name)
    own = f"references.{project_files.table_stem(name)}"
    meanings: dict[str, set[str]] = {}
    for node in _statements_run_on_import(tree.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            given = import_meanings(node)
            for alias in node.names:
                module = getattr(node, "module", None) or ""
                local = alias.asname or alias.name
                from_database = module == f"references.{database}" and alias.name == table
                if module == own or from_database:
                    given[local] = f"own {alias.name}"
                elif module.startswith("references.") and module.endswith(f"__{alias.name}"):
                    # A table comes from its own reference or from its Database's module.
                    given[local] = (f"{alias.name} from "
                                    f"{module.removesuffix(f'__{alias.name}')}")
        else:
            given = dict.fromkeys(_bound_names(node), ast.dump(node))
        for bound, meaning in given.items():
            meanings.setdefault(bound, set()).add(meaning)
    return meanings


def _check_one_meaning(reference: str, logic: str, name: str) -> None:
    """The reference and the logic become one file, so a name can stand for one thing only."""
    in_reference = _name_meanings(_upgrade_tree(reference, name), name)
    in_logic = _name_meanings(_upgrade_tree(logic, name), name)
    stem = project_files.table_stem(name)
    for bound in sorted(in_reference.keys() & in_logic.keys() - {"*"}):
        meanings = in_reference[bound] | {f"own {bound}"}
        if not in_logic[bound] <= meanings:
            _stop_table_upgrade(
                project_files.table_notebook(stem),
                f"The name {bound} has two meanings, one in the logic of {name} and one in "
                f"{project_files.REFERENCE.shown(stem)}.",
                why="Toolbox 9 keeps both in one file.",
                fix=f"Rename {bound} in the logic, everywhere it is used there (for an import, "
                f"write `import {bound} as other_name` or `from x import {bound} as "
                "other_name`)")


def _without_its_own_name_again(logic: str, name: str) -> str:
    """The logic without the line an older convert wrote for a table whose query reads the
    table itself, such as `orders = mart_dev.orders`: in one file with the table, the name is
    the table's already."""
    database, table = split_table_name(name)
    tree = _upgrade_tree(logic, name)
    again = {}
    imports_database = False
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "references":
            imports_database |= any(alias.name == database and not alias.asname
                                    for alias in node.names)
        assignment = one_assignment(node)
        if assignment and assignment[0] == table and (
                ast.unparse(assignment[1]) == f"{database}.{table}"):
            again[node] = ""
    return edited_python(logic, again) if imports_database and again else logic


def table_text(reference: str, logic: str, name: str, names: dict[str, str],
               root: Path) -> str:
    """The file with the description, imports, Table or SavedTable, Decisions and logic."""
    logic = _without_its_own_name_again(logic, name)
    _check_one_meaning(reference, logic, name)
    text = reference.rstrip() + "\n\n" + logic
    _upgrade_tree(text, name)
    text = _current_comments(text, name)
    tree = reference_tree(text, name, root)
    taken = names_in_use(tree)
    edits = rewrite_reference_imports(tree, names, name, taken, own=name)
    text = rewritten_loads(edited_python(text, edits), names)
    edits = _table_edits(_upgrade_tree(text, name), text, bool(logic), taken, name)
    written = _imports_first(edited_python(text, edits), name)
    _upgrade_tree(written, name)
    return written


def _imports_project(text: str) -> bool:
    """Whether code imports the 8.x project module or a function of it. Code Python can't read
    imports nothing."""
    try:
        imports = ProjectImports([ast.parse(text)])
    except SyntaxError:
        return False
    return bool(imports.modules or imports.functions)


def block_text(text: str, names: dict[str, str], relative: str, root: Path) -> str:
    """A Building block's imports, its project.load calls and any Database names it used to
    read a table."""
    if "references" not in text and not _imports_project(text):
        return text
    tree = reference_tree(text, relative, root)
    taken = names_in_use(tree)
    written = edited_python(text, rewrite_reference_imports(tree, names, relative, taken))
    written = rewritten_loads(written, names)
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


class ProjectImports:
    """The names code gives the 8.x project module, and each function imported from it."""

    def __init__(self, trees: list[ast.Module]) -> None:
        self.modules: set[str] = set()
        self.functions: dict[str, str] = {}
        for tree in trees:
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self._add_from(node)
                elif isinstance(node, ast.Import):
                    self._add_import(node)

    def _add_from(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            local = alias.asname or alias.name
            if node.module == "sqlglot_composer" and alias.name == "project":
                self.modules.add(local)
            elif node.module == "sqlglot_composer.project":
                self.functions[local] = alias.name

    def _add_import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name == "sqlglot_composer.project":
                self.modules.add(alias.asname or alias.name)
            elif alias.name == "sqlglot_composer":
                self.modules.add(f"{alias.asname or alias.name}.project")

    def action(self, node: ast.expr) -> str | None:
        """The function of the project module this names, such as load for project.load."""
        if isinstance(node, ast.Attribute) and ast.unparse(node.value) in self.modules:
            return node.attr
        if isinstance(node, ast.Name):
            return self.functions.get(node.id)
        return None


def _nodes_outside_functions(node: ast.AST) -> Iterator[ast.AST]:
    """The node and what is in it, except the bodies of functions, which run when called."""
    yield node
    body = []
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        body = node.body
    for child in ast.iter_child_nodes(node):
        if child not in body:
            yield from _nodes_outside_functions(child)


def fixed_table_name(call: ast.Call) -> str | None:
    """The table project.load is given, when its name is written out in the call."""
    arguments = [*call.args, *(given.value for given in call.keywords)]
    if len(arguments) != 1 or not isinstance(arguments[0], ast.Constant):
        return None
    name = arguments[0].value
    return name if isinstance(name, str) else None


def rewritten_loads(text: str, names: dict[str, str]) -> str:
    """Import a table's file in place of project.load("mart.team_day"). The import goes in the
    function that uses it, so two tables that load each other still import. A load whose table
    the Upgrade can't read stays, for a mark."""
    tree = ast.parse(text)
    imports = ProjectImports([tree])
    taken = names_in_use(tree)
    lines = text.splitlines()
    edits: dict[ast.stmt | ast.expr, str] = {}
    before: dict[int, list[str]] = {}
    local_names: dict[str, str] = {}
    functions = [node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for scope in [tree, *functions]:
        imported = set()
        for statement in scope.body:
            first = first_line_of(statement)
            indent = lines[first - 1][:statement.col_offset]
            if indent.strip():
                continue  # it shares its line with another statement
            for call in _nodes_outside_functions(statement):
                if not isinstance(call, ast.Call) or imports.action(call.func) != "load":
                    continue
                table = fixed_table_name(call)
                if table not in names.values():
                    continue
                if table not in local_names:
                    preferred = table.replace(".", "_")
                    local_names[table] = reserve_import_name(preferred, preferred, taken)
                if table not in imported:
                    before.setdefault(first, []).append(
                        f"{indent}import tables.{table} as {local_names[table]}")
                    imported.add(table)
                edits[call] = local_names[table]
    if not edits:
        return text
    _drop_unused_project_import(tree, edits)
    return edited_python(text, edits, before)


def _drop_unused_project_import(tree: ast.Module,
                                edits: dict[ast.stmt | ast.expr, str]) -> None:
    """Take the project module out of the imports once no code but the loads rewritten used
    it."""
    rewritten: set[ast.AST] = set()
    for call in edits:
        rewritten.update(ast.walk(call))
    used = {node.id for node in ast.walk(tree)
            if isinstance(node, ast.Name) and node not in rewritten}
    for node in tree.body:
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.module == "sqlglot_composer":
            unused = "project"
        elif node.module == "sqlglot_composer.project":
            unused = "load"
        else:
            continue
        kept = [ast.unparse(alias) for alias in node.names
                if alias.name != unused or (alias.asname or alias.name) in used]
        if not kept:
            edits[node] = ""
        elif len(kept) < len(node.names):
            edits[node] = f"from {node.module} import {', '.join(kept)}"


def first_line_of(statement: ast.stmt) -> int:
    """A statement's first line, a function's first decorator before its def."""
    decorators = getattr(statement, "decorator_list", [])
    return min([statement.lineno, *(decorator.lineno for decorator in decorators)])


def _new_reference_import(node: ast.AST, names: dict[str, str]) -> str | None:
    """The import from tables/ that replaces one from references/, if this is one."""
    if isinstance(node, ast.ImportFrom) and node.module == "references":
        modules = [(f"references.{alias.name}", alias) for alias in node.names]
    elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("references."):
        modules = [(node.module, alias) for alias in node.names]
    elif isinstance(node, ast.Import):
        modules = [(alias.name, alias) for alias in node.names
                   if alias.name.startswith("references.")]
    else:
        return None
    whole_module = isinstance(node, ast.Import) or node.module == "references"
    lines = []
    for module, alias in modules:
        stem = module.removeprefix("references.")
        if stem in names and whole_module:
            local = alias.asname or stem
            lines.append(f"`import tables.{names[stem]} as {local}`")
        elif stem in names:
            lines.append(f"`from tables.{names[stem]} import {ast.unparse(alias)}`")
        elif not whole_module and f"{stem}.{alias.name}" in names.values():
            lines.append(f"`from tables.{stem}.{alias.name} import {ast.unparse(alias)}`")
        else:
            in_database = [name for name in names.values() if name.startswith(f"{stem}.")]
            if in_database:
                example = in_database[0]
                lines.append(f"`from tables.{example} import {example.split('.')[1]}`, one "
                             f"such line for each table of {stem} this code reads,")
    return " and ".join(lines) or None


# What does in Toolbox 9 what a function of the 8.x project module did.
_ONBOARD = "Use the cells of admin/onboarding.ipynb in its place"
_ON_THE_TABLE = "Import the table from its file in tables/ and call its {} in its place"
_LINEAGE = ("Write `from sqlglot_composer import lineage`, then `lineage.{}`, where root is "
            "the path to your Project's folder")
_REPLACEMENT_FOR_ACTION = {
    "new_table": _ONBOARD,
    "add_references": _ONBOARD,
    "convert": _ONBOARD,
    "compare_batch": _ONBOARD,
    "check_references": "Call check(query) on the Project in its place",
    "remove_table": _ON_THE_TABLE.format("remove()"),
    "remove_reference": ("A source table has no remove(): once nothing imports its file in "
                         "tables/, delete the file"),
    "promote": _ON_THE_TABLE.format("promote()"),
    "run_tables": _ON_THE_TABLE.format("write(execute)"),
    "table_reference": "Import the table from its file in tables/ in its place",
    "export_project_lineage": _LINEAGE.format("export_project_lineage(root)"),
    "export_lineage_difference": _LINEAGE.format("export_lineage_difference(root)"),
    "record_lineage_state": _LINEAGE.format('record_lineage_state(root, "by hand")'),
    "seed_tables": ("Nothing takes its place: give a Scheduled run's loop the days to fill in "
                    "its days = line"),
    "new_run_value": ("Nothing takes its place: write the function in building_blocks/ and use "
                      "run_value(your_function) in the table's file"),
}


def missing_action_mark(action: str) -> str:
    """What to do about a call Toolbox 9's Project has no method for."""
    in_its_place = _REPLACEMENT_FOR_ACTION.get(
        action, "Nothing takes its place by that name. To see what a Project can do, run "
        "`from sqlglot_composer import Project`, then help(Project)")
    return f"Toolbox 9's Project has no {action}. {in_its_place}."


def _project_action_mark(action: str, call: ast.Call | None) -> str:
    """What to write in place of a call to the 8.x project module."""
    from . import project  # project imports upgrades

    if action == "load":
        table = fixed_table_name(call) if call is not None else None
        named = table is not None and "." in table
        example = table if named else "mart.team_day"
        return ("Toolbox 9 has no project.load. Import the table's own file in its place, "
                f"{'as in' if named else 'for example'} "
                f"`import tables.{example} as {example.split('.')[1]}`.")
    if action == "start":
        return ("In Toolbox 9, start is called on Project itself. Write "
                "`from sqlglot_composer import Project`, then `Project.start()`.")
    if hasattr(project.Project, action):
        return (f"In Toolbox 9, {action} is a method of a Project. Write "
                "`from sqlglot_composer import Project`, then "
                f"`Project(\".\").{action}(...)`, with the path to your Project's folder in "
                "place of the dot.")
    return missing_action_mark(action)


def marks_for_9(texts: list[str], names: dict[str, str]) -> list[tuple[int, int, str]]:
    """What each line that still needs 8.x is to become, as (which text, line, mark). The
    texts are one file's cells, which share their names. Code Python can't read has none."""
    from .upgrades import without_magics

    trees = []
    for text in texts:
        try:
            trees.append(ast.parse(without_magics(text)))
        except SyntaxError:
            trees.append(ast.Module(body=[], type_ignores=[]))
    imports = ProjectImports(trees)
    marks = []
    for index, tree in enumerate(trees):
        calls = {node.func: node for node in ast.walk(tree) if isinstance(node, ast.Call)}
        for node in ast.walk(tree):
            line = getattr(node, "lineno", 0)
            new_import = _new_reference_import(node, names)
            if new_import is not None:
                marks.append((index, line, "Toolbox 9 has no references/. Write "
                              f"{new_import} in place of this import."))
            elif isinstance(node, ast.ImportFrom) and node.module == "sqlglot_composer.project":
                for alias in node.names:
                    marks.append((index, line, _project_action_mark(alias.name, None)))
            elif isinstance(node, ast.Attribute):
                action = imports.action(node)
                if action is not None:
                    marks.append((index, line, _project_action_mark(action, calls.get(node))))
    return list(dict.fromkeys(marks))
