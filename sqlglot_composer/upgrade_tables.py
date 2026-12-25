"""Read an 8.13 table's Python as text for the Upgrade to 9.

Nothing is run here: upgrade_proof.py runs the old files and the new ones, and compares what
they give. The logic and the definitions it uses keep their original source. Only imports, the
table constructor and the Decisions need to change.
"""

from __future__ import annotations

import ast
import io
import keyword
import re
import symtable
import sys
import tokenize
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple, NoReturn

from . import project_files
from .core.refusals import refuse
from .sql_builder.core.shared import in_words, split_table_name
from .notebooks import LOGIC, first_line, read_cells
from .table_files import function_called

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
TOOLBOX = "sqlglot_composer"
# The names `from sqlglot_composer import *` gives since each version that 8.10's didn't give.
NAMES_ADDED = {
    "8.13": ("as_day", "as_of", "days_between", "earliest_partition", "run_log", "today_in"),
    "9.0": ("Project", "SQLBuilder", "SavedTable", "check_columns", "script_tag_answers",
            "script_tag_function", "with_result_names"),
}
# The names 8.x's gave that 9 took out, with what to do where one is called.
NAMES_TAKEN_OUT = {
    "export_hive": "A table's export() writes its Hive to the .hql beside its file",
    "seed_copy": ("Nothing takes its place: give a Scheduled run's loop the days to fill in "
                  "its days = line"),
    "write_table_reference": 'onboarding.add_table("ops.jobs", query) writes a table\'s file',
}
# Where the helpers and the logic start in a table's text, until its file is written.
_PART_STARTS = "# --- project.upgrade(): the next part of the file starts here ---\n"
# The Decision lines of a Table reference, which are the table's own, never another's.
_DECISION_LINES = ("KIND", "WRITE", "VERSION", "SEED", "TAGS")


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


def names_read(text: str, file: str) -> set[str]:
    """Each name code reads that its module has to give it, the names of functions too."""
    return _globals_read(symtable.symtable(text, file, "exec"))


def bound_names(node: ast.stmt) -> set[str]:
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


def _is_the_setup_cell(tree: ast.Module) -> bool:
    """Whether a cell connects to the warehouse, as connect(conn) or my_api.connect() does."""
    called = [node.func for node in ast.walk(tree) if isinstance(node, ast.Call)]
    return any(getattr(function, "attr", getattr(function, "id", "")) == "connect"
               for function in called)


def _one_import_a_name(node: ast.Import | ast.ImportFrom) -> list[tuple[set[str], str]]:
    """An import as one line for each name, so a helper brings the names it reads alone. A name
    9 took out is left out: its import would stop the whole file."""
    return [({binding_name(alias)}, _import_of(node, [alias])) for alias in node.names
            if not _is_taken_out(node, alias)]


def _is_worked_out(node: ast.stmt) -> bool:
    """Whether a statement of the setup cell does something as it runs, as
    conn = my_api.connect() does. A function's def and a value written out do nothing."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return bool(node.decorator_list)
    assignment = one_assignment(node)
    if assignment is None:
        return not isinstance(node, (ast.Import, ast.ImportFrom))
    try:
        ast.literal_eval(assignment[1])
    except (TypeError, ValueError):
        return True
    return False


def _other_definitions(text: str, *, later: bool) -> list[tuple[set[str], str | None]]:
    """Definitions, or None where copying a definition alone could give the wrong value. A value
    the setup cell works out, such as conn, is none: it would open a connection each time the
    table is imported."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    definitions = []
    is_setup = _is_the_setup_cell(tree)
    # Python ends a line at \n alone, where splitlines() ends one at a pasted U+2028 too.
    lines = text.split("\n")
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            definitions += _one_import_a_name(node)
            continue
        if is_setup and _is_worked_out(node):
            continue
        names = bound_names(node)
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
        source = "\n".join(lines[first - 1:node.end_lineno]).rstrip()
        if len(ast.parse(source).body) > 1:
            source = ast.get_source_segment(text, node)
        definitions.append((names, source))
    return definitions


def _needed_helpers(logic: str, before: list[str], after: list[str], file: str,
                    root: Path) -> str:
    """Follow the logic's reads back through other definitions, in notebook order. A name the
    logic gives itself, by a star import too, never comes from another cell: 8.x ran the logic
    cell alone."""
    scope = symtable.symtable(logic, file, "exec")
    defined = {item.get_name() for item in scope.get_symbols()
               if item.is_assigned() or item.is_imported()}
    defined.update(_names_star_imported(ast.parse(logic), root))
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
            if source is None or names & (carried | defined):
                helper = sorted(names & needed)[0]
                _stop_table_upgrade(file, f"The logic uses {helper}. Give {helper} its final "
                                    "value in one definition before the # logic cell.")
            chosen[number] = source
            carried.update(names)
            more.update(_globals_read(symtable.symtable(source, file, "exec")))
        needed = more - defined
    return "\n\n".join(chosen[number] for number in sorted(chosen))


def _notebook_code(notebook: Path) -> list[str]:
    """Each code cell's text, its lines ended as Python ends them: a cell pasted on Windows can
    hold two characters there, which a file written on Windows would make into two ends."""
    return [text.replace("\r\n", "\n").replace("\r", "\n")
            for kind, text in read_cells(notebook) if kind == "code"]


def names_the_setup_cell_made(notebook: Path) -> set[str]:
    """Each name the setup cell worked out, such as conn, which no table's file holds."""
    names: set[str] = set()
    for text in _notebook_code(notebook):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        if _is_the_setup_cell(tree) and first_line(text) != LOGIC:
            for node in tree.body:
                if _is_worked_out(node):
                    names.update(bound_names(node))
    return names


def notebook_logic(notebook: Path, root: Path) -> str:
    """The logic and the definitions it takes from other cells, without running any of them."""
    cells = _notebook_code(notebook)
    logic = [text for text in cells if first_line(text) == LOGIC]
    if len(logic) != 1:
        _stop_table_upgrade(notebook.name, "It needs one code cell starting with # logic.")
    _upgrade_tree(logic[0], notebook.name)
    index = cells.index(logic[0])
    code = _without_an_older_seed(logic[0], notebook.name)
    helpers = _needed_helpers(code, cells[:index], cells[index + 1:], notebook.name, root)
    code = code.strip().removeprefix(LOGIC).lstrip("\n")
    code = code.removeprefix("# 2. The logic: imports, the rows it reads, and functions only\n")
    return f"{helpers}\n\n{_PART_STARTS}{code}" if helpers else code


def _names_loaded(node: ast.AST) -> set[str]:
    return {each.id for each in ast.walk(node)
            if isinstance(each, ast.Name) and isinstance(each.ctx, ast.Load)}


def _without_an_older_seed(logic: str, file: str) -> str:
    """The logic without the seed() a convert before 8.10 wrote, which called seed_copy, and
    without the imports it alone read: 9 has no Seed."""
    tree = _upgrade_tree(logic, file)
    seeds = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name == "seed" and "seed_copy" in _names_loaded(node)]
    read_elsewhere: set[str] = set()
    read_by_seed: set[str] = set()
    for node in tree.body:
        (read_by_seed if node in seeds else read_elsewhere).update(_names_loaded(node))
    if not seeds or "seed" in read_elsewhere:
        return logic
    edits: dict[ast.stmt | ast.expr | ast.alias, str] = dict.fromkeys(seeds, "")
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            kept = [alias for alias in node.names
                    if binding_name(alias) not in read_by_seed - read_elsewhere]
            if len(kept) < len(node.names):
                edits[node] = _import_of(node, kept)
    return edited_python(logic, edits)


def _import_of(node: ast.Import | ast.ImportFrom, names: list[ast.alias]) -> str:
    """The import with only these of its names; "" with none."""
    if not names:
        return ""
    line = f"import {', '.join(ast.unparse(alias) for alias in names)}"
    if isinstance(node, ast.Import):
        return line
    return f"from {'.' * node.level}{node.module or ''} {line}"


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


# --- What an import gives ---------------------------------------------------------------------


def names_given_in_8(version: str) -> list[str]:
    """The names `from sqlglot_composer import *` gave in an 8.x version, such as "8.10"."""
    from . import public, upgrades  # both import this file

    added: set[str] = set()
    for since, names in NAMES_ADDED.items():
        if upgrades.is_older(version, than=since):
            added.update(names)
    names = dict.fromkeys(["TOOLBOX_VERSION", "VERSION", *public.__all__, *NAMES_TAKEN_OUT])
    return [name for name in names if name not in added]


def _version_of(root: Path) -> str:
    from . import upgrades  # it imports this file

    return upgrades.project_version(root) or upgrades.FIRST_UPGRADABLE


def _is_in_the_toolbox(name: str) -> bool:
    """Whether 9 has a public name, or a module such as admin, of this name."""
    return hasattr(sys.modules[__package__], name)


def _is_taken_out(node: ast.Import | ast.ImportFrom, alias: ast.alias) -> bool:
    return (isinstance(node, ast.ImportFrom) and node.module == TOOLBOX
            and alias.name in NAMES_TAKEN_OUT and not _is_in_the_toolbox(alias.name))


def _module_named(node: ast.ImportFrom, module: str) -> str:
    """The module an import names, in full, where the code in `module` writes `from .dates`."""
    if not node.level:
        return node.module or ""
    package = module.split(".")[:-node.level]
    return ".".join([*package, node.module or ""]).rstrip(".")


def names_given(module: str, root: Path, rewritten: dict[str, str] | None = None,
                within: tuple[str, ...] = ()) -> dict[str, str]:
    """Each name `from <module> import *` gives, with the import that gives it alone, such as
    {"FIRST_DAY": "from building_blocks.dates import FIRST_DAY"}. The Project's own files are
    read as text and never run, one in `rewritten`, by its path, as its new text. What another
    module gives isn't known here, so it gives none."""
    if module == TOOLBOX:
        return {name: f"from {TOOLBOX} import {name}"
                for name in names_given_in_8(_version_of(root))}
    path = root.joinpath(*module.split("."))
    path = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
    if module in within or not path.is_file():
        return {}
    text: str | bytes = path.read_bytes()
    text = (rewritten or {}).get(path.relative_to(root).as_posix(), text)
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return {}  # it gives nothing in Python either
    given: dict[str, str] = {}
    exported = None
    for node in _statements_run_on_import(tree.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            given.update(_names_imported(node, module, root, rewritten, (*within, module)))
            continue
        given.update({name: f"from {module} import {name}" for name in bound_names(node)})
        assignment = one_assignment(node)
        if assignment and assignment[0] == "__all__":
            exported = [item.value for item in ast.walk(assignment[1])
                        if isinstance(item, ast.Constant)]
    if exported is not None:
        return {name: given[name] for name in exported if name in given}
    return {name: line for name, line in given.items() if not name.startswith("_")}


def _names_imported(node: ast.Import | ast.ImportFrom, module: str, root: Path,
                    rewritten: dict[str, str] | None = None, within: tuple[str, ...] = ()
                    ) -> dict[str, str]:
    """Each name an import in `module` gives, a star import's too, with the import that gives
    it alone."""
    given: dict[str, str] = {}
    for alias in node.names:
        if isinstance(node, ast.Import):
            given[binding_name(alias)] = f"import {ast.unparse(alias)}"
        elif alias.name == "*":
            given.update(names_given(_module_named(node, module), root, rewritten, within))
        else:
            given[binding_name(alias)] = (f"from {_module_named(node, module)} import "
                                          f"{ast.unparse(alias)}")
    return given


def _is_star(node: ast.AST) -> bool:
    return isinstance(node, ast.ImportFrom) and node.names[0].name == "*"


def _names_star_imported(tree: ast.Module, root: Path) -> dict[str, str]:
    """Each name the star imports of a logic cell give, with the import that gives it alone."""
    given: dict[str, str] = {}
    for node in _statements_run_on_import(tree.body):
        if isinstance(node, ast.ImportFrom) and _is_star(node):
            given.update(_names_imported(node, "", root))
    return given


def _reads_references(line: str) -> bool:
    return line.startswith(("from references", "import references"))


def _with_edits_in_place(text: str, tree: ast.Module,
                         edits: dict[ast.stmt | ast.expr | ast.alias, str]) -> str:
    """The code with each edit made; an import taken out of a function or a try leaves pass, as
    it may have been all there was."""
    for node in edits:
        if not edits[node] and isinstance(node, ast.stmt) and node not in tree.body:
            edits[node] = "pass"
    return edited_python(text, edits) if edits else text


def with_tables_named(text: str, module: str, file: str, root: Path) -> str:
    """The code with an import of its own for each table and Database it read through a
    Building block, in `from building_blocks.common import *`: in 9 a file imports each table
    it reads, and a Database is no module to hand on."""
    tree = _upgrade_tree(text, file)
    unbound = names_read(text, file).difference(*(bound_names(node) for node in tree.body))
    edits: dict[ast.stmt | ast.expr | ast.alias, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        source = _module_named(node, module)
        if source.split(".")[0] in ("references", TOOLBOX):
            continue
        given = names_given(source, root)
        kept, lines = [], []
        for alias in node.names:
            if alias.name == "*":
                kept.append(alias)
                lines += [given[name] for name in sorted(unbound & given.keys())
                          if _reads_references(given[name])]
            elif _reads_references(given.get(alias.name, "")):
                table = ast.parse(given[alias.name]).body[0]
                table.names[0].asname = binding_name(alias)
                lines.append(ast.unparse(table))
            else:
                kept.append(alias)
        if lines:
            joined = "\n" + " " * node.col_offset
            edits[node] = joined.join(filter(None, [_import_of(node, kept), *lines]))
    return _with_edits_in_place(text, tree, edits)


def with_toolbox_imports_mended(text: str, file: str) -> str:
    """The code with its imports of the Toolbox's names as 9 gives them. A name from a file 9
    moved, such as sqlglot_composer.conditions, comes from sqlglot_composer itself, if it is a
    public one: the proof stops at any other. A name 9 took out leaves the import, which would
    stop the whole file: only a function that calls it stops, and it gets a mark."""
    tree = _upgrade_tree(text, file)
    edits: dict[ast.stmt | ast.expr | ast.alias, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        kept = [alias for alias in node.names if not _is_taken_out(node, alias)]
        if len(kept) < len(node.names):
            edits[node] = _import_of(node, kept)
        folder, _, moved = (node.module or "").partition(".")
        if (folder == TOOLBOX and moved and not is_a_toolbox_file(moved)
                and all(_is_in_the_toolbox(alias.name) for alias in node.names)):
            names = ", ".join(ast.unparse(alias) for alias in node.names)
            edits[node] = f"from {TOOLBOX} import {names}"
    return _with_edits_in_place(text, tree, edits)


def is_a_toolbox_file(module: str) -> bool:
    """Whether 9's Toolbox has a file or folder of this name, such as running."""
    path = Path(__file__).parent.joinpath(*module.split("."))
    return path.is_dir() or path.with_suffix(".py").is_file()


class StarImport(NamedTuple):
    """An `from sqlglot_composer import *` of code from 8.x, under names of yours that 9's gives
    too, such as days_between: which text it is in, the import, each such name with the import
    that gives yours, and each one the code above makes itself, with its line."""

    index: int
    node: ast.ImportFrom
    yours: dict[str, str]
    made: dict[str, int]


def star_imports_over_yours(texts: list[str], module: str, root: Path) -> list[StarImport]:
    """Each star import of the Toolbox in one file's texts, a notebook's cells or its whole
    text, that takes the place of a name of yours. 8.x's didn't give it, so yours was read."""
    from .upgrades import without_magics

    added = set().union(*NAMES_ADDED.values()) - set(names_given_in_8(_version_of(root)))
    yours: dict[str, str] = {}
    made: dict[str, int] = {}
    found = []
    for index, text in enumerate(texts):
        try:
            tree = ast.parse(without_magics(text))
        except SyntaxError:
            continue  # a cell in another language
        for node in _statements_run_on_import(tree.body):
            if isinstance(node, ast.ImportFrom) and _is_star(node) and node.module == TOOLBOX:
                if yours or made:
                    found.append(StarImport(index, node, yours.copy(), made.copy()))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for name, line in _names_imported(node, module, root).items():
                    if name in added and not line.startswith(f"from {TOOLBOX}"):
                        yours[name] = line
            else:
                made.update(dict.fromkeys(bound_names(node) & added, node.lineno))
    return found


def with_your_names_kept(texts: list[str], module: str, file: str, root: Path) -> list[str]:
    """The texts of one file, with each name of yours that 9's star import gives too imported
    again under it. One the file makes itself is refused, as no import gives it back."""
    edits: dict[int, dict[ast.stmt | ast.expr | ast.alias, str]] = {}
    for index, node, yours, made in star_imports_over_yours(texts, module, root):
        for name, line in made.items():
            _stop_table_upgrade(
                file, f"Line {line} makes {name}, and from sqlglot_composer import * under it "
                f"now gives a {name} of the Toolbox's own.",
                why="The code below the import would read the Toolbox's in place of yours.",
                fix=f"Rename {name} in {file}, everywhere it is used")
        joined = "\n" + " " * node.col_offset
        edits.setdefault(index, {})[node] = joined.join(
            [ast.unparse(node), *sorted(yours.values())])
    return [edited_python(text, edits[index]) if index in edits else text
            for index, text in enumerate(texts)]


def marks_for_star_imports(texts: list[str], module: str, root: Path
                           ) -> list[tuple[int, int, str]]:
    """The mark for each star import of a script of yours that takes the place of a name of
    yours, as (which text, line, mark)."""
    marks = []
    for index, node, yours, made in star_imports_over_yours(texts, module, root):
        names = in_words(sorted([*yours, *made]))
        write = " and ".join(f"`{line}`" for line in sorted(yours.values()))
        what = f"write {write} under it" if yours else "rename yours"
        marks.append((index, node.lineno, f"In Toolbox 9 this import gives {names} too, in "
                      f"place of yours. To keep yours, {what}."))
    return marks


def reads_no_longer_given(texts: list[str], module: str, root: Path,
                          blocks: dict[str, str]) -> list[tuple[int, int, str, str, str]]:
    """Each table or Database the texts of one file read through a Building block that no
    longer gives it, once `blocks` hold their new text, by path: which text, the line of the
    block's import, the name, the block's module, and the 8.x import that gives it."""
    from .upgrades import without_magics

    trees = []
    for text in texts:
        try:
            trees.append(ast.parse(without_magics(text)))
        except SyntaxError:
            trees.append(ast.Module(body=[], type_ignores=[]))
    read, bound = set(), set()
    for tree in trees:
        read |= _names_loaded(tree)
        for node in tree.body:
            bound |= bound_names(node)
    lost = []
    for index, tree in enumerate(trees):
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            source = _module_named(node, module)
            before = names_given(source, root)
            after = names_given(source, root, blocks)
            wanted = {alias.name for alias in node.names}
            if "*" in wanted:
                wanted = read - bound
            lost += [(index, node.lineno, name, source, before[name])
                     for name in sorted(wanted & (before.keys() - after.keys()))
                     if _reads_references(before[name])]
    return lost


def reference_tree(text: str, file: str, root: Path, reads: set[str] | None = None
                   ) -> ast.Module:
    """Write out what a star import from references/ gives: a Database's, the tables its
    __all__ names, only those in `reads` when it is given; a Table reference's, the names the
    reference holds. Its table's new file holds the logic too, whose names it never gave."""
    tree = _upgrade_tree(text, file)
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.names[0].name != "*":
            continue
        if not node.module or not node.module.startswith("references."):
            continue
        database = node.module.removeprefix("references.")
        path = root / project_files.REFERENCE.shown(database)
        if not path.is_file():
            continue
        if not project_files.is_database_module(path):
            given = names_given(node.module, root)
            handed_on = {name for name, line in given.items() if name not in _DECISION_LINES
                         and not line.startswith(f"from {TOOLBOX}")}
            handed_on |= (reads or set()) - {"Table"}
            node.names = [ast.copy_location(ast.alias(name=name), node)
                          for name in given if name in handed_on]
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
                              for item in exports.elts
                              if reads is None or item.value in reads]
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
    # In a function or a try, an import may be all there is.
    nothing = dict.fromkeys(ast.walk(tree), "pass") | dict.fromkeys(tree.body, "")
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        join = "\n" + " " * node.col_offset
        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.startswith("references."):
                edits[node] = join.join(_from_reference(node, names, own)) or nothing[node]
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
        edits[node] = join.join(lines) or nothing[node]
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


def _saved_table_import(tree: ast.Module) -> dict[ast.stmt | ast.expr | ast.alias, str]:
    """The edit that has the Table reference import SavedTable for Table. A later import of
    Table is the user's own logic's, such as for a hint."""
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == TOOLBOX:
            for alias in node.names:
                if alias.name == "Table":
                    local_name = f" as {alias.asname}" if alias.asname else ""
                    return {alias: f"SavedTable{local_name}"}
    return {}


def _table_edits(tree: ast.Module, text: str, saved: bool, taken: set[str],
                 name: str, keeps_seed: bool) -> dict[ast.stmt | ast.expr | ast.alias, str]:
    """Change the table's class, remove SEED unless some code reads it, and expose the Script
    tag Decisions, which TAGS holds: always in the Table reference, and in the logic where a
    script_tag(TAGS[...]) reads it. Any other TAGS of the logic is the user's own."""
    edits = _saved_table_import(tree) if saved else {}
    holds_tags = len(text.split("\n"))
    if not _reads_script_tags(tree):
        holds_tags = len(text.partition(_PART_STARTS)[0].split("\n"))
    constructor = "SavedTable" if saved else "Table"
    tags = False
    for node in tree.body:
        assignment = one_assignment(node)
        if not assignment:
            continue
        target, value = assignment
        if target == "SEED" and not keeps_seed:
            edits[node] = ""
        elif target == "TAGS" and node.lineno <= holds_tags:
            if tags:
                _stop_table_upgrade(name, "There are two TAGS assignments.")
            edits[node] = _script_tag_decisions(value, text, taken, name)
            tags = True
        elif (target == split_table_name(name)[1] and isinstance(value, ast.Call)
              and isinstance(value.func, ast.Name) and value.func.id == "Table"):
            edits[value.func] = constructor
    return edits


def _reads_script_tags(tree: ast.Module) -> bool:
    """Whether code gives an answer in TAGS to script_tag or tag_text, as convert writes it."""
    return any(isinstance(node, ast.Call) and "TAGS" in _names_loaded(node)
               and function_called(node) in ("script_tag", "tag_text")
               for node in ast.walk(tree))


def _opening_imports(statements: list[ast.stmt]) -> list[ast.stmt]:
    """The imports above any other statement. One that shares its line with other code stays,
    and so does the import _script_tag_decisions writes above the lines it is for."""
    opening: list[ast.stmt] = []
    for node in statements:
        if (not isinstance(node, (ast.ImportFrom, ast.Import))
                or node.names[0].name == "script_tag_function"):
            return [each for each in opening if each.end_lineno < node.lineno]
        opening.append(node)
    return opening


def _imports_first(text: str, name: str) -> str:
    """Put the imports that open the reference, the helpers and the logic under the description,
    in that order. Every other line stays where it stands: an import below a constant of its
    name gives the name its value, and one below a sys.path line needs that line first."""
    table = split_table_name(name)[1]
    futures: list[str] = []
    imports: list[str] = []
    parts: list[str] = []
    description = ""
    for number, part in enumerate(text.split(_PART_STARTS)):
        tree = _upgrade_tree(part, name)
        lines = part.split("\n")
        statements = tree.body
        moved: set[int] = set()
        if number == 0 and ast.get_docstring(tree) is not None:
            description = "\n".join(lines[:statements[0].end_lineno])
            moved.update(range(statements[0].end_lineno))
            statements = statements[1:]
        opening = _opening_imports(statements)
        for node in statements:
            if not isinstance(node, (ast.ImportFrom, ast.Import)):
                continue
            if table in bound_names(node):
                _stop_table_upgrade(name, f"An import uses {table}, the table's own name. "
                                    "Give the import a different name with as.")
            place = range(node.lineno - 1, node.end_lineno)
            is_future = isinstance(node, ast.ImportFrom) and node.module == "__future__"
            if moved.isdisjoint(place) and (is_future or node in opening):
                source = "\n".join(lines[place.start:place.stop])
                (futures if is_future else imports).append(source)
                moved.update(place)
        rest = "\n".join(line for i, line in enumerate(lines) if i not in moved)
        parts.append(rest.strip("\n").rstrip())
    # The last of two the same, as each import gives its name what the last one gave it.
    imports = list(reversed(dict.fromkeys(reversed(imports))))
    head = [description, "\n".join([*dict.fromkeys(futures), *imports])]
    return "\n\n".join(filter(None, [*head, "\n\n\n".join(filter(None, parts))])) + "\n"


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
            given = dict.fromkeys(bound_names(node), ast.dump(node))
        for bound, meaning in given.items():
            meanings.setdefault(bound, set()).add(meaning)
    return meanings


def _check_one_meaning(reference: str, logic: str, name: str, root: Path) -> None:
    """The reference and the logic become one file, so a name can stand for one thing only."""
    _check_no_star_name_replaced(reference, logic, name, root)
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


def _check_no_star_name_replaced(reference: str, logic: str, name: str, root: Path) -> None:
    """Refuse a name the reference makes, such as a constant or an Alias, that the logic reads
    from a star import: the reference's lines come after that import now."""
    in_reference = _name_meanings(_upgrade_tree(reference, name), name)
    tree = _upgrade_tree(logic, name)
    given = _names_star_imported(tree, root)
    read = names_read(logic, name) - _name_meanings(tree, name).keys()
    shown = project_files.REFERENCE.shown(project_files.table_stem(name))
    for bound in sorted(in_reference.keys() & given.keys() & read):
        meaning = _name_meanings(_upgrade_tree(given[bound], name), name)[bound]
        if not meaning <= in_reference[bound] | {f"own {bound}"}:
            _stop_table_upgrade(
                shown, f"The name {bound} has two meanings, one in {shown} and one in the "
                f"logic of {name}, which a star import gives it: `{given[bound]}`.",
                why="Toolbox 9 keeps both in one file.",
                fix=f"Rename {bound} in {shown}, and wherever it is imported from there, or "
                "take its line out if nothing uses it")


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


def _with_absolute_imports(reference: str, name: str) -> str:
    """A Table reference with `from .ops__jobs import jobs` as `from references.ops__jobs
    import jobs`, since its file moves."""
    tree = _upgrade_tree(reference, name)
    module = f"references.{project_files.table_stem(name)}"
    edits: dict[ast.stmt | ast.expr | ast.alias, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level:
            names = ", ".join(ast.unparse(alias) for alias in node.names)
            edits[node] = f"from {_module_named(node, module)} import {names}"
    return edited_python(reference, edits)


def table_text(reference: str, logic: str, name: str, names: dict[str, str],
               root: Path, keeps_seed: bool = False) -> str:
    """The file with the description, imports, Table or SavedTable, Decisions and logic.
    `keeps_seed` says some code reads a SEED line, so it stays, a constant like any other."""
    reference = with_toolbox_imports_mended(_with_absolute_imports(reference, name), name)
    logic = with_toolbox_imports_mended(with_tables_named(logic, "", name, root), name)
    logic = _without_its_own_name_again(logic, name)
    _check_one_meaning(reference, logic, name, root)
    text = f"{reference.rstrip()}\n\n{_PART_STARTS}{logic}" if logic else reference
    _upgrade_tree(text, name)
    text = _current_comments(text, name)
    tree = reference_tree(text, name, root, reads=names_read(text, name))
    taken = names_in_use(tree)
    edits = rewrite_reference_imports(tree, names, name, taken, own=name)
    text = rewritten_loads(edited_python(text, edits), names)
    edits = _table_edits(_upgrade_tree(text, name), text, bool(logic), taken, name, keeps_seed)
    written = _imports_first(edited_python(text, edits), name)
    written = with_your_names_kept([written], f"tables.{name}", name, root)[0]
    _upgrade_tree(written, name)
    return written


def block_text(text: str, names: dict[str, str], relative: str, root: Path, *,
               hands_on: bool = True) -> str:
    """A Building block's imports, its project.load calls and any Database names it used to
    read a table. Unless it `hands_on` what it doesn't read itself, a Database's star import
    leaves only the tables it reads."""
    try:
        ast.parse(text)
    except SyntaxError:
        if "references" not in text:
            return text  # no code of 8.x's to change
    module = ".".join(Path(relative).with_suffix("").parts)
    text = with_tables_named(text, module, relative, root)
    text = with_toolbox_imports_mended(text, relative)
    reads = None if hands_on else names_read(text, relative)
    tree = reference_tree(text, relative, root, reads=reads)
    taken = names_in_use(tree)
    written = edited_python(text, rewrite_reference_imports(tree, names, relative, taken))
    written = rewritten_loads(written, names)
    written = with_your_names_kept([written], module, relative, root)[0]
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


def loop_of_imports(planned: dict[str, str]) -> list[str]:
    """A Building block that imported a Table reference now also imports its logic. The first
    table whose imports lead back to it, even through another Building block, as the modules
    from it to the last, which imports it; [] with none."""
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
                    return path
                if dependency in files:
                    pending.append([*path, dependency])
    return []


def refuse_loop(path: list[str]) -> NoReturn:
    """Refuse a table whose imports lead back to it, as loop_of_imports gives them."""
    table = path[0]
    chain = " imports ".join([*path, table])
    said = (f"The imports form a loop. {chain}. Move one of these imports inside the function "
            "that uses it.")
    if path[-1].startswith("building_blocks."):
        block = f"{path[-1].replace('.', '/')}.py"
        name = table.removeprefix("tables.")
        said += (f" If no function in {block} reads {name}, take its import out of {block}, "
                 "and write it in the # logic cell of each table that reads it.")
    _stop_table_upgrade(table, said)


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
    lines = text.split("\n")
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


def new_import_for(line: str, names: dict[str, str]) -> str:
    """What to write in 9 in place of an import from references/, such as
    `from references import ops`."""
    return _new_reference_import(ast.parse(line).body[0], names) or f"`{line}`"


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


def project_action_mark(action: str, call: ast.Call | None) -> str:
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


def marks_for_names_left_out(text: str, from_the_setup_cell: set[str]) -> list[tuple[int, str]]:
    """The mark for each function that reads a name its file no longer gives, as (line, mark):
    one 9 took out of the Toolbox, or one the old notebook's setup cell made."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    given = set().union(*(bound_names(node) for node in tree.body))
    marks = []
    for node in tree.body:
        for name in sorted(_names_loaded(node) - given):
            if name in NAMES_TAKEN_OUT and not _is_in_the_toolbox(name):
                marks.append((node.lineno,
                              f"Toolbox 9 has no {name}. {NAMES_TAKEN_OUT[name]}."))
            elif name in from_the_setup_cell:
                marks.append((node.lineno, f"The setup cell of the old notebook made {name}, "
                              "and a table's file opens no connection as it is imported. Give "
                              f"this function {name} as an argument, or take it out."))
    return marks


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
                    marks.append((index, line, project_action_mark(alias.name, None)))
            elif isinstance(node, ast.Attribute):
                action = imports.action(node)
                if action is not None:
                    marks.append((index, line, project_action_mark(action, calls.get(node))))
    return list(dict.fromkeys(marks))
