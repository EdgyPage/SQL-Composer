"""Read an 8.13 table's Python as text for the Upgrade to 9.

Nothing is run here: upgrade_proof.py runs the old files and the new ones, and compares what
they give. The logic and the definitions it uses keep their original source. Only imports, the
table constructor and the Decisions need to change.

A file that can't be read so raises CannotCarry. upgrades.py decides what that stops: the
Upgrade, where a table or a Scheduled run that works needs the file, and else nothing: the file
gets a box in the checklist. What it stops for, it says in one refusal, refuse_to_carry.
"""

from __future__ import annotations

import ast
import builtins
import io
import re
import symtable
import tokenize
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple, NoReturn

from . import project_files
from .core.refusals import refuse
from .sql_builder.core.shared import (
    in_words, shortened, singular_or_plural, split_table_name,
)
from .notebooks import LOGIC, first_line, read_cells_if_readable
from .project_shared import PLACEHOLDER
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
            "script_tag_function"),
}
# The names 8.x's gave that 9's doesn't, with what to do where one is read. older_calls.py
# holds each, to import by name.
NAMES_TAKEN_OUT = {
    "export_hive": "import it by name, as in `from sqlglot_composer import export_hive`: the "
    "star import no longer gives it",
    "seed_copy": "it is refused when called: a Scheduled run writes a table's past days",
    "write_table_reference": "it is refused when called: `onboarding.add_table(...)` adds a "
    "table you read",
}
# A comment on a file's first or second line that names its encoding, as PEP 263 has it.
_NAMES_AN_ENCODING = re.compile(r"[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+")
# Where the helpers and the logic start in a table's text, until its file is written.
_PART_STARTS = "# --- project.upgrade(): the next part of the file starts here ---\n"
# The Decision lines of a Table reference, which are the table's own, never another's.
_DECISION_LINES = ("KIND", "WRITE", "VERSION", "SEED", "TAGS")


# Why a table's name has to be one Python can import.
IMPORTED_BY_NAME = "In Toolbox 9 a table's file is imported by the table's own name."
# Why the Upgrade reads each file as text.
NEEDS_NAMES = ("The Upgrade needs to find each table and its imports without running your "
               "files.")
# references/__init__.py, as a module whose own `from .ops__jobs import jobs` is read right.
_INIT_FILE = "references.__init__"


class CannotCarry(Exception):  # noqa: N818 - it says what happened
    """Raised for a file the Upgrade can't carry into 9 as it is: the file, what is wrong with
    it, why that matters, and the step that mends it, with no full stop; `step_in_9` is the
    step once the Upgrade went on without it, where it is another. `was_broken` says that
    8.x couldn't read it either. `table` is the table whose name alone is what is wrong.
    `read_by` holds each file found to read it."""

    def __init__(self, file: str, problem: str, step: str, why: str = NEEDS_NAMES, *,
                 step_in_9: str = "", was_broken: bool = False, table: str = "") -> None:
        super().__init__(f"{file}: {problem}")
        self.file = file
        self.problem = problem
        self.step = step
        self.step_in_9 = step_in_9 or step
        self.why = why
        self.was_broken = was_broken
        self.table = table
        self.read_by: list[str] = []
        self.made_of = [file]

    def in_its_files(self, reference: str, notebook: str) -> CannotCarry:
        """The same, of a table's text, which the Upgrade put together from its Table reference
        and its notebook's logic, "" for a table with none: the files the user has."""
        shown = f"{reference} and the # logic cell of {notebook}" if notebook else reference
        found = CannotCarry(shown, self.problem, self.step, self.why,
                            step_in_9=self.step_in_9, was_broken=self.was_broken,
                            table=self.table)
        found.made_of = [reference, notebook] if notebook else [reference]
        return found

    def for_reader(self, file: str) -> CannotCarry:
        """The same, as found by reading `file`."""
        found = CannotCarry(self.file, self.problem, self.step, self.why,
                            step_in_9=self.step_in_9, was_broken=self.was_broken,
                            table=self.table)
        found.read_by = [file]
        return found

    def problem_in(self, file: str) -> str:
        """What is wrong, as the checklist says it of `file`, which may only read this one."""
        if file in self.made_of:
            return self.problem
        return f"It reads {self.file}. {self.problem}"

    def problem_and_readers(self) -> str:
        """What is wrong, and each other file that reads this one."""
        others = [file for file in dict.fromkeys(self.read_by) if file != self.file]
        if not others:
            return self.problem
        reads = singular_or_plural(len(others), "reads", "read")
        return f"{self.problem} {in_words(others)} {reads} it."


def refuse_to_carry(stops: list[CannotCarry]) -> NoReturn:
    """Stop the Upgrade, naming every file at once that a table or a Scheduled run needs and
    that can't be carried, each with the step that mends it."""
    found: dict[str, CannotCarry] = {}
    for stop in stops:
        first = found.setdefault(str(stop), stop)
        if first is not stop:
            first.read_by += stop.read_by
    if len(found) == 1:
        [stop] = found.values()
        refuse(what=f"project.upgrade() cannot update {stop.file}. "
               f"{stop.problem_and_readers()}",
               why=f"{stop.why} The Project is as it was before this call.",
               fix=f"{stop.step}, then run the Upgrade again.", error=ValueError)
    problem_lines, step_lines = [], []
    for number, stop in enumerate(found.values(), 1):
        problem_lines.append(f"\n{number}. {stop.file}: {stop.problem_and_readers()}")
        step_lines.append(f"\n{number}. {stop.file}: {stop.step}.")
    refuse(what=f"project.upgrade() cannot update {len(found)} files.{''.join(problem_lines)}",
           why="A table that works or a Scheduled run needs each of them, so going on without "
           "one would stop it. Any other file it can't read only gets a box in the checklist. "
           "The Project is as it was before this call.",
           fix=f"Do each of these, then run the Upgrade again.{''.join(step_lines)}",
           error=ValueError)


def _stop_table_upgrade(
        file: str, problem: str, why: str = NEEDS_NAMES,
        fix: str = "Check the named file and its imports", *,
        was_broken: bool = False) -> NoReturn:
    raise CannotCarry(file, problem, fix, why, was_broken=was_broken)


def _upgrade_tree(text: str, file: str) -> ast.Module:
    try:
        return ast.parse(text)
    except SyntaxError as error:
        _stop_table_upgrade(file, f"Python stopped at {_quoted_line(text, error.lineno or 1)}. "
                            f"{error.msg}.", was_broken=True)


def _quoted_line(text: str, line: int) -> str:
    """A line of code as the user wrote it, for a message about text the Upgrade put together:
    its lines have other numbers in the user's files."""
    code = text.split("\n")[line - 1].strip()
    return f"`{shortened(code, 100)}`"


def why_python_cant_read(path: Path) -> str | None:
    """Why Python can't read a .py file, as a sentence, or None where it can."""
    file = project_files.read_python(path)
    if file is None:
        return ("Python can't read it, as it isn't saved in UTF-8 and its first line names no "
                "encoding.")
    try:
        ast.parse(file.text)
    except (SyntaxError, ValueError) as error:
        return _why_not_python(file.text, error)
    return None


def _why_not_python(text: str, error: SyntaxError | ValueError) -> str:
    blank = PLACEHOLDER.search(text)
    if blank is not None:
        return f"It was never filled in, as its {blank[0]} says."
    if isinstance(error, SyntaxError):
        return f"Python stops at line {error.lineno}: {error.msg}."
    return f"Python can't read it: {error}."


# What the checklist says after why Python can't read a file.
STAYS_UNREAD = ("8.x couldn't read it either, so it stays as it is. Delete it if you don't "
                "need it.")


def one_assignment(node: ast.AST) -> tuple[str, ast.expr] | None:
    if (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)):
        return node.targets[0].id, node.value
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
        return node.target.id, node.value
    return None


# --- What references/ holds ------------------------------------------------------------------


class References(NamedTuple):
    """What references/ and the Table folders hold. By a file's name with no ending, such as
    ops__jobs: `names`, the table of each Table reference the Upgrade carries, and
    `not_carried`, why another table can't be, which stops whatever needs it. `box_texts` is
    what the checklist says of a file, by its path."""

    names: dict[str, str]
    not_carried: dict[str, CannotCarry]
    box_texts: dict[str, str]


class _TableMade(NamedTuple):
    """A Table(...) of a file: the variable it is given to, and its name, "" for one that isn't
    written out."""

    variable: str
    name: str


def _is_table_call(call: ast.expr, tree: ast.Module) -> bool:
    """Whether a call makes a Table: Table(...), sc.Table(...) under `import sqlglot_composer
    as sc`, or T(...) under `import Table as T`."""
    if not isinstance(call, ast.Call):
        return False
    tables, modules = {"Table"}, set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(TOOLBOX):
            tables |= {alias.asname or alias.name for alias in node.names
                       if alias.name == "Table"}
        elif isinstance(node, ast.Import):
            modules |= {alias.asname or alias.name for alias in node.names
                        if alias.name == TOOLBOX}
    if isinstance(call.func, ast.Attribute):
        return call.func.attr == "Table" and ast.unparse(call.func.value) in modules
    return isinstance(call.func, ast.Name) and call.func.id in tables


def _tables_made(tree: ast.Module) -> list[_TableMade]:
    """Each Table(...) a file gives a variable at its top."""
    made = []
    for node in tree.body:
        assigned = one_assignment(node)
        if assigned is None or not _is_table_call(assigned[1], tree):
            continue
        variable, call = assigned
        arguments = [given.value for given in call.keywords if given.arg == "name"]
        arguments += call.args[:1]
        name = ""
        if len(arguments) == 1 and isinstance(arguments[0], ast.Constant):
            name = str(arguments[0].value)
        made.append(_TableMade(variable, name))
    return made


def _not_for_python(file: str, name: str) -> CannotCarry:
    """Why a table you read whose name Python can't import can't be carried, and what to
    do."""
    view, hive = project_files.view_to_make(name)
    stem, variable = project_files.table_stem(view), split_table_name(view)[1]
    reference = project_files.REFERENCE.shown(stem)
    step = (f"Make a view of {name} with a name Python can import, in a Database you can write "
            f"to: {hive} Then rename {file} to {reference}, write {variable} = "
            f'Table("{view}", ...) in it, and import `from references.{stem} import '
            f"{variable}` where {name} is read, or take the import out where nothing uses it")
    in_9 = (f"Make a view of it, {hive} Then run onboarding.add_table(\"{view}\", query), and "
            f"import `from {table_module(view)} import {variable}`")
    return CannotCarry(file, f"Python can't import a table named {name}.", step,
                       IMPORTED_BY_NAME, step_in_9=in_9, table=name)


def saved_table_not_for_python(file: str, name: str) -> CannotCarry:
    """The same of a table whose own logic writes it. A view would keep the rows it had, as
    nothing would write the table, so its table takes another name."""
    database, table = split_table_name(name)
    new_name, _ = project_files.view_to_make(name)
    stem = project_files.table_stem(new_name)
    hive = f"ALTER TABLE `{database}`.`{table}` RENAME TO {new_name};"
    variable = split_table_name(new_name)[1]
    step = (f"Give your table a name Python can import: {hive} Then write that name in {file} "
            f"and in the table's notebook, and name both files and the Table folder {stem}. "
            "Write the new name in each file named above that reads it too, in its import, as "
            f"in `from references.{stem} import {variable}`, and in "
            f'project.load("{new_name}"), and in admin/registry.csv')
    in_9 = (f"Give your table a name Python can import: {hive} "
            f"{_step_to_make_its_file(new_name)}")
    return CannotCarry(file, f"Python can't import a table named {name}.", step,
                       IMPORTED_BY_NAME, step_in_9=in_9, table=name)


def _step_to_make_its_file(name: str) -> str:
    """How to have a table in 9 from the notebook the Upgrade didn't carry."""
    return (f'Make its file with onboarding.add_table("{name}", query), and put its # logic '
            "cell there, below a SavedTable in place of its Table. Where it is read, write "
            f"`from {table_module(name)} import {split_table_name(name)[1]}`")


def _why_its_name_wont_do(stem: str, made: list[_TableMade]) -> tuple[str, str]:
    """What is wrong with the Table reference of a table with logic of its own, and what to
    write in its place."""
    name = project_files.table_name_of_stem(stem)
    table = split_table_name(name)[1]
    for each in made:
        if each.name == name:
            return (f"It gives {name} the name {each.variable}.",
                    f"Write {table} = Table(...) in it, and {table} in each import of it")
    tables_in_it = [each.name for each in made if each.name]
    if tables_in_it:
        return (f"It holds {in_words(tables_in_it)}, and its name and its notebook's are "
                f"{name}'s.",
                "Name the file, the Table folder and its notebook for the table, with two "
                "underscores in place of the dot, as references/ops__jobs.py is for ops.jobs")
    return (f"It doesn't write its table out, as in {table} = Table(\"{name}\", ...).",
            f'Write {table} = Table("{name}", ...) in it, the name and the columns written out')


def _box_of_your_file(made: list[_TableMade], names: dict[str, str]) -> str:
    """What the checklist says of a file in references/ that is no Table reference 9 carries."""
    from . import project

    tables_in_it = list(dict.fromkeys(each.name or each.variable for each in made))
    copied = [name for name in tables_in_it if name in names.values()]
    if copied:
        [first, *_] = copied
        return (f"It holds {first} again, which is in {project.table_file_path(first)} now, so "
                "9 makes no table of this file, and it stays as it is. Delete it if it is a "
                "copy you don't need.")
    if tables_in_it:
        return (f"It stays where it is, and each import of it still works. It holds "
                f"{in_words(tables_in_it)}, and 9 looks for each table in a file of its own, "
                "tables/<db>/<table>.py. To have project.tables list one, move it there, and "
                "change each import of it.")
    return ("It holds no table, so it stays where it is, and each import of it still works. 9 "
            "has no use for references/: move the file to building_blocks/ when you like, and "
            "change each import of it.")


def read_references(root: Path) -> References:
    """Sort each file of references/, and each Table notebook, by what the Upgrade can do with
    it. The table's name comes from Table(...): splitting the file's name at __ can split a
    Database's."""
    found = References({}, {}, {})
    others: dict[str, list[_TableMade]] = {}
    for path in project_files.table_references(root):
        shown = project_files.REFERENCE.shown(path.stem)
        unread = why_python_cant_read(path)
        if unread is not None:
            found.box_texts[shown] = f"{unread} {STAYS_UNREAD}"
            continue
        made = _tables_made(ast.parse(project_files.python_text(path)))
        own = [each for each in made if each.name and (
            project_files.table_stem(each.name) == path.stem)]
        if own and not project_files.is_importable(own[-1].name):
            found.not_carried[path.stem] = _not_for_python(shown, own[-1].name)
        elif own and own[-1].variable == split_table_name(own[-1].name)[1]:
            found.names[path.stem] = own[-1].name
            second = [each.name or each.variable for each in made if each not in own]
            if second:
                found.box_texts[shown] = _box_of_a_second_table(own[-1].name, second)
        else:
            others[path.stem] = made
    _sort_the_others(root, others, found)
    return found


def _box_of_a_second_table(name: str, second: list[str]) -> str:
    """What the checklist says of the Table reference of `name`, which holds others too."""
    from . import project

    return (f"It held {in_words(second)} beside {name}, so {project.table_file_path(name)} "
            "holds both now, and each import of them works. 9 looks for a table in a file of "
            f"its own, so project.tables lists {name} alone. To have it list "
            f"{in_words(second)}, move that Table(...) to its own file, "
            "tables/<db>/<table>.py, and change each import of it.")


def _sort_the_others(root: Path, others: dict[str, list[_TableMade]], found: References
                     ) -> None:
    """Sort the files with no Table reference of their name, and the Table notebooks with
    none."""
    for stem, made in others.items():
        shown = project_files.REFERENCE.shown(stem)
        is_a_copy = any(each.name in found.names.values() for each in made)
        if is_a_copy or not (root / project_files.table_notebook(stem)).is_file():
            found.box_texts[shown] = _box_of_your_file(made, found.names)
            continue
        problem, step = _why_its_name_wont_do(stem, made)
        found.not_carried[stem] = CannotCarry(
            shown, problem, step, "In Toolbox 9 a table's file is imported by the table's own "
            "name, and the Upgrade reads that name without running your files.",
            step_in_9=_step_to_make_its_file(project_files.table_name_of_stem(stem)))
    for notebook in sorted((root / "tables").glob("*__*/*.ipynb")):
        stem = notebook.stem
        if notebook.parent.name != stem or stem in found.names or stem in found.not_carried:
            continue
        shown = project_files.REFERENCE.shown(stem)
        name = project_files.table_name_of_stem(stem)
        problem = f"Its Table reference, {shown}, is missing."
        if (root / shown).is_file():
            problem = f"Its Table reference, {shown}, gives no table {name}."
        found.not_carried[stem] = CannotCarry(
            project_files.table_notebook(stem), problem,
            f'Write {shown}, with {split_table_name(name)[1]} = Table("{name}", ...)',
            "Each table's file in 9 starts from its Table reference.",
            step_in_9=_step_to_make_its_file(name))


# What the name of a file in references/ is, without its .py. Linux stops at one of more than
# 255 bytes, as a whole sentence of a script would be, and an accented letter is two or more.
_A_FILES_STEM = re.compile(r"\w+")
_LONGEST_STEM_BYTES = 250


def is_your_file(stem: str, names: dict[str, str], root: Path) -> bool:
    """Whether references/<stem>.py is a file of the user's that stays there, and so does each
    import of it: no Table reference, and no Database the Project actions wrote. `stem` may be
    any text a script holds."""
    if (stem in names or not _A_FILES_STEM.fullmatch(stem)
            or len(stem.encode("utf-8")) > _LONGEST_STEM_BYTES):
        return False
    path = root / project_files.REFERENCE.shown(stem)
    return path.is_file() and not project_files.is_database_module(path)


def reference_text(path: Path) -> str:
    """A Table reference's text for its new file, which is UTF-8: without the comment that
    names another encoding."""
    lines = project_files.python_text(path).split("\n")
    file = project_files.read_python(path)
    if file is not None and not file.encoding.startswith("utf-8"):
        lines[:2] = [line for line in lines[:2] if not _NAMES_AN_ENCODING.match(line)]
    return "\n".join(lines)


def has_blank_columns(text: str) -> bool:
    """Whether a Table reference's columns are still the Template's <COLUMNS>."""
    return any(isinstance(node, ast.keyword) and node.arg == "columns"
               and PLACEHOLDER.search(ast.unparse(node.value))
               for node in ast.walk(ast.parse(text)))


# --- What code reads from references/ ---------------------------------------------------------


class _Read(NamedTuple):
    """What code reads from references/: the file's name, such as ops__jobs, the name it takes
    from it, "" for the whole file, and the line."""

    stem: str
    name: str
    line: int


def _file_it_is_from(stem: str, name: str, root: Path) -> str:
    """The file in references/ that gives a name: for one read through a Database, the file
    the Database imports it from."""
    line = names_given(f"references.{stem}", root, every=True).get(name, "")
    if not is_a_database(stem, root) or not line.startswith("from references."):
        return stem
    return ast.parse(line).body[0].module.removeprefix("references.")


def is_a_database(stem: str, root: Path) -> bool:
    path = root / project_files.REFERENCE.shown(stem)
    return path.is_file() and project_files.is_database_module(path)


def _read_from_references(tree: ast.Module, module: str, root: Path) -> list[_Read]:
    """Each thing the code of `module` reads from references/. A star import, or an import of a
    whole Database, reads only the names the code goes on to use."""
    loaded = _names_loaded(tree)
    found = []
    for node in ast.walk(tree):
        source = _module_named(node, module) if isinstance(node, ast.ImportFrom) else ""
        if source.startswith("references."):
            stem = source.removeprefix("references.")
            names = [alias.name for alias in node.names]
            if names == ["*"]:
                names = sorted(loaded & names_given(source, root).keys())
            found += [_Read(_file_it_is_from(stem, name, root), name, node.lineno)
                      for name in names]
        elif source == "references" or _imports_whole_references(node):
            for alias in node.names:
                stem = alias.name.removeprefix("references.")
                if not is_a_database(stem, root):
                    found.append(_Read(stem, "", node.lineno))
                    continue
                local = alias.asname or alias.name
                names = [use.attr for use in ast.walk(tree) if isinstance(use, ast.Attribute)
                         and ast.unparse(use.value) == local]
                found += [_Read(_file_it_is_from(stem, name, root), name, node.lineno)
                          for name in names]
    return found


def imports_from_reference(texts: list[str], module: str, root: Path, stem: str, name: str
                           ) -> bool:
    """Whether the code of `module`, a notebook's cells or a file's text, takes `name` from
    references/<stem>.py, by an import of it or of the whole file."""
    code = ast.Module(_trees_of(texts), [])
    attributes = {node.attr for node in ast.walk(code) if isinstance(node, ast.Attribute)}
    return any(read.stem == stem and (read.name == name or (
        not read.name and name in attributes))
        for read in _read_from_references(code, module, root))


def reads_not_carried(tree: ast.Module, module: str, root: Path, references: References
                      ) -> list[tuple[int, CannotCarry]]:
    """Each thing the code of `module` reads that 9 has no place for, with its line: a table
    that can't be carried, by an import or by its name in project.load(...), or a line of the
    user's in a Database's file."""
    found = []
    for stem, name, line in _read_from_references(tree, module, root):
        if stem in references.not_carried:
            found.append((line, references.not_carried[stem]))
        elif is_a_database(stem, root) and name in names_given(
                f"references.{stem}", root, every=True):
            found.append((line, CannotCarry(
                project_files.REFERENCE.shown(stem),
                f"It holds {name}, a line of yours, and 9 has no file for a Database.",
                f"Move {name} into a file in building_blocks/, and import it from there",
                "8.x's Project actions wrote that file, and Toolbox 9 has none, so the name "
                "would be gone.")))
    for name, line in tables_loaded(tree):
        stop = references.not_carried.get(project_files.table_stem(name))
        if stop is not None:
            found.append((line, stop))
    return found


def tables_loaded(tree: ast.Module) -> list[tuple[str, int]]:
    """Each table code names in project.load(...), project.table_reference(...) or, as 9
    has it, project.table(...), with its line. A setup file the code runs may be what imports
    project."""
    imports = ProjectImports([tree])
    imports.modules.add("project")
    found = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and imports.action(node.func) in ("load", "table_reference", "table")):
            name = fixed_table_name(node)
            if name is not None:
                found.append((name, node.lineno))
    return found


# Python's own calls for the day or the time now, which no Run day moves.
_PYTHONS_NOW = ("datetime.date.today", "datetime.datetime.today", "datetime.datetime.now",
                "datetime.datetime.utcnow")


def asks_python_for_the_day(text: str) -> bool:
    """Whether code reads datetime.date.today() or datetime.now(), by whatever name it imports
    each: under a loop's Run day, only the Toolbox's today() moves."""
    tree = ast.parse(text)
    imported = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "datetime":
            imported |= {binding_name(alias): f"datetime.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            imported |= {binding_name(alias): alias.name for alias in node.names}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            start, _, rest = ast.unparse(node).partition(".")
            if f"{imported.get(start)}.{rest}" in _PYTHONS_NOW:
                return True
    return False


def files_needed(starts: list[tuple[str, ast.Module]], root: Path) -> set[str]:
    """Each .py file of the Project, by its path, that the code of `starts` imports, each its
    module's name and its tree, or that one of those files imports in turn. A Database is not
    followed: it imports every table it has, read or not."""
    needed: set[str] = set()
    pending = list(starts)
    while pending:
        module, tree = pending.pop()
        for imported in modules_read(list(ast.walk(tree)), module):
            path = _project_file_of(imported, root)
            if path is None or project_files.is_database_module(path):
                continue
            relative = path.relative_to(root).as_posix()
            if relative in needed:
                continue
            needed.add(relative)
            if why_python_cant_read(path) is None:
                pending.append((imported, ast.parse(project_files.python_text(path))))
    return needed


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
    """An import as one line for each name, so a helper brings the names it reads alone."""
    return [({binding_name(alias)}, _import_of(node, [alias])) for alias in node.names]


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
    logic gives itself, by a star import too, never comes from another cell, and neither does
    one of Python's own, such as sorted: 8.x ran the logic cell alone."""
    scope = symtable.symtable(logic, file, "exec")
    defined = {item.get_name() for item in scope.get_symbols()
               if item.is_assigned() or item.is_imported()}
    defined.update(_names_star_imported(ast.parse(logic), root))
    given_already = defined | set(dir(builtins))
    needed = _globals_read(scope) - given_already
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
        needed = more - given_already
    return "\n\n".join(chosen[number] for number in sorted(chosen))


def _notebook_code(notebook: Path) -> list[str]:
    """Each code cell's text, its lines ended as Python ends them: a cell pasted on Windows can
    hold two characters there, which a file written on Windows would make into two ends. None
    of a notebook Jupyter couldn't open."""
    return [text.replace("\r\n", "\n").replace("\r", "\n")
            for kind, text in read_cells_if_readable(notebook) or [] if kind == "code"]


def logic_cell_count(notebook: Path) -> int:
    """How many cells of a Table notebook start with # logic. 8.x ran the first alone."""
    return sum(first_line(text) == LOGIC for text in _notebook_code(notebook))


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


def logic_cell_text(notebook: Path, root: Path) -> str:
    """A Table notebook's # logic cell as it stands, the one cell 8.x's project.load ran. Of two
    the first is the table's."""
    file = notebook.relative_to(root).as_posix()
    logic = [text for text in _notebook_code(notebook) if first_line(text) == LOGIC]
    if not logic:
        problem = "It has no code cell starting with # logic, so 8.x read no logic in it."
        if read_cells_if_readable(notebook) is None:
            problem = "It isn't a notebook Jupyter can open, so 8.x couldn't read it either."
        _stop_table_upgrade(file, problem, was_broken=True)
    try:
        ast.parse(logic[0])
    except (SyntaxError, ValueError) as error:
        _stop_table_upgrade(file, "8.x couldn't run its # logic cell. "
                            f"{_why_not_python(logic[0], error)}", was_broken=True)
    return logic[0]


def notebook_logic(notebook: Path, root: Path) -> str:
    """The logic and the definitions it takes from other cells, without running any of them."""
    file = notebook.relative_to(root).as_posix()
    logic = logic_cell_text(notebook, root)
    cells = _notebook_code(notebook)
    index = cells.index(logic)
    after = [text for text in cells[index + 1:] if first_line(text) != LOGIC]
    code = _without_an_older_seed(logic, file)
    helpers = _needed_helpers(code, cells[:index], after, file, root)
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


def table_module(name: str) -> str:
    """The module of a table's file in 9: tables.ops.jobs for ops.jobs, and for OPS.jobs too, as
    a Database's folder is in small letters."""
    from . import project, upgrades  # both import this file

    return upgrades.module_of(project.table_file_path(name))


def _table_import(name: str, alias: ast.alias, own: str) -> str:
    """A table or Alias imported directly, or already defined in its own file."""
    if name == own:
        if alias.asname:
            return f"{alias.asname} = {alias.name}"
        return ""
    return f"from {table_module(name)} import {ast.unparse(alias)}"


def _check_module_uses(tree: ast.Module, local: str, file: str) -> None:
    """Only rewrite a module's attributes when the name has a single meaning."""
    root = local.split(".")[0]
    for node in ast.walk(tree):
        if not isinstance(node, ast.alias) and binding_name(node) == root:
            _stop_table_upgrade(file, f"{root} names both an import and a local value. "
                                "Give the import a different name with as.")


def _check_database_reads(tree: ast.Module, text: str, local: str, file: str) -> None:
    """Removing a Database import is safe only if every read names a table directly. `text` is
    the code `tree` was read from."""
    bases = {node.value for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for node in ast.walk(tree):
        if node in bases or not isinstance(node, (ast.Name, ast.Attribute)):
            continue
        if ast.unparse(node) in (local, local.split(".")[0]):
            _stop_table_upgrade(file, f"{_quoted_line(text, node.lineno)} uses the Database "
                                f"{local} without a table name. Give the table name after a "
                                f"dot. For a table called jobs, write {local}.jobs.")


def reserve_import_name(preferred: str, fallback: str, taken: set[str]) -> str:
    """Choose a name that stays free even inside the user's functions."""
    alias = preferred if preferred not in taken else fallback
    while alias in taken:
        alias += "_"
    taken.add(alias)
    return alias


def _rewrite_database_import(database: str, local: str, tree: ast.Module, text: str,
                             names: dict[str, str], own: str,
                             edits: dict[ast.stmt | ast.expr, str], taken: set[str],
                             file: str) -> list[str]:
    """Replace a Database import and each use, as ops.jobs becomes jobs."""
    _check_module_uses(tree, local, file)
    _check_database_reads(tree, text, local, file)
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
            line = f"from {table_module(full)} import {table}"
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


def _module_named(node: ast.ImportFrom, module: str) -> str:
    """The module an import names, in full, where the code in `module` writes `from .dates`."""
    if not node.level:
        return node.module or ""
    package = module.split(".")[:-node.level]
    return ".".join([*package, node.module or ""]).rstrip(".")


def _project_file_of(module: str, root: Path, beside: Path | None = None) -> Path | None:
    """The Project's file a module is read from, or None for a library's: a folder's __init__.py
    before a .py file of the same name, as Python reads them. A Scheduled run's file is looked
    for in the Project's root, which 8.x's Setup cell puts first on the path, then `beside` it,
    in its own folder."""
    *folders, name = module.split(".")
    for start in filter(None, (root, beside)):
        for path in (start.joinpath(*folders, name, "__init__.py"),
                     start.joinpath(*folders, f"{name}.py")):
            if path.is_file():
                return path
    return None


def names_given(module: str, root: Path, rewritten: dict[str, str] | None = None,
                within: tuple[str, ...] = (), *, every: bool = False,
                beside: Path | None = None) -> dict[str, str]:
    """Each name `from <module> import *` gives, with the import that gives it alone, such as
    {"FIRST_DAY": "from building_blocks.dates import FIRST_DAY"}; with `every`, each name an
    import can take from it, its __all__ aside. The Project's own files are
    read as text and never run, one in `rewritten`, by its path, as its new text. `beside` is
    the folder of the Scheduled run that imports it. What another module gives isn't known
    here, so it gives none."""
    if module == TOOLBOX:
        return {name: f"from {TOOLBOX} import {name}"
                for name in names_given_in_8(_version_of(root))}
    path = _project_file_of(module, root, beside)
    if module in within or path is None:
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
            given.update(_names_imported(node, module, root, rewritten, (*within, module),
                                         beside=beside))
            continue
        given.update({name: f"from {module} import {name}" for name in bound_names(node)})
        assignment = one_assignment(node)
        if assignment and assignment[0] == "__all__":
            exported = [item.value for item in ast.walk(assignment[1])
                        if isinstance(item, ast.Constant)]
    if exported is not None and not every:
        return {name: given[name] for name in exported if name in given}
    return {name: line for name, line in given.items() if not name.startswith("_")}


def _names_imported(node: ast.Import | ast.ImportFrom, module: str, root: Path,
                    rewritten: dict[str, str] | None = None, within: tuple[str, ...] = (),
                    *, beside: Path | None = None) -> dict[str, str]:
    """Each name an import in `module` gives, a star import's too, with the import that gives
    it alone."""
    given: dict[str, str] = {}
    for alias in node.names:
        if isinstance(node, ast.Import):
            given[binding_name(alias)] = f"import {ast.unparse(alias)}"
        elif alias.name == "*":
            given.update(names_given(_module_named(node, module), root, rewritten, within,
                                     beside=beside))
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


class StarImport(NamedTuple):
    """A `from sqlglot_composer import *` of code from 8.x, or a star import of a file that has
    one, under names of yours that 9's gives too, such as days_between: which text it is in,
    the import, each such name with the import that gives yours, and each one the code above
    makes itself, with its line."""

    index: int
    node: ast.ImportFrom
    yours: dict[str, str]
    made: dict[str, int]


def _trees_of(texts: list[str]) -> list[ast.Module]:
    """Each text of one file as Python reads it, a cell's magics left out; empty for one it
    can't read, such as a cell in another language."""
    from .upgrades import without_magics

    trees = []
    for text in texts:
        try:
            trees.append(ast.parse(without_magics(text)))
        except (SyntaxError, ValueError):
            trees.append(ast.Module(body=[], type_ignores=[]))
    return trees


class _StarSource(NamedTuple):
    """Where a star import gets names the Project's files don't make: TOOLBOX, or a library, and
    the file of the Project that star-imports it, "" for the code being read."""

    module: str
    file: str


def _star_sources(node: ast.ImportFrom, module: str, root: Path, beside: Path | None,
                  within: tuple[str, ...] = (), file: str = "") -> list[_StarSource]:
    """Each source a star import in `module` reaches, itself or through the star imports of the
    Project's files, in the order Python reads them. A file with an __all__ hands on only the
    names it lists."""
    imported = _module_named(node, module)
    path = _project_file_of(imported, root, beside)
    if imported == TOOLBOX or path is None:
        return [_StarSource(imported, file)]
    if imported in within or why_python_cant_read(path) is not None:
        return []
    found = []
    tree = ast.parse(project_files.python_text(path))
    for each in _statements_run_on_import(tree.body):
        assignment = one_assignment(each)
        if assignment and assignment[0] == "__all__":
            return []
        if _is_star(each):
            found += _star_sources(each, imported, root, beside, (*within, imported),
                                   path.relative_to(root).as_posix())
    return found


def _names_new_since(root: Path) -> set[str]:
    """The names 9's star import gives that the Toolbox this Project was written with didn't."""
    return set().union(*NAMES_ADDED.values()) - set(names_given_in_8(_version_of(root)))


def star_imports_over_yours(texts: list[str], module: str, root: Path,
                            beside: Path | None = None) -> list[StarImport]:
    """Each star import in one file's texts, a notebook's cells or its whole text, that brings
    the Toolbox's names, itself or through a file of the Project, and takes the place of a name
    of yours. 8.x's didn't give it, so yours was read. A name the code imports again below it
    is yours still. `beside` is a Scheduled run's own folder."""
    added = _names_new_since(root)
    trees = _trees_of(texts)
    read = set().union(*map(_names_loaded, trees))
    yours: dict[str, str] = {}
    made: dict[str, int] = {}
    found: list[StarImport] = []
    for index, tree in enumerate(trees):
        for node in _statements_run_on_import(tree.body):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                now_made = dict.fromkeys(bound_names(node) & added, node.lineno)
                made.update(now_made)
                yours = {name: line for name, line in yours.items() if name not in now_made}
                continue
            given = _names_imported(node, module, root, beside=beside)
            sources = _star_sources(node, module, root, beside) if _is_star(node) else []
            if any(source.module == TOOLBOX for source in sources):
                # A name the file it imports makes is that file's, in 8.x and in 9.
                found.append(StarImport(
                    index, node, {name: yours[name] for name in yours.keys() - given.keys()},
                    {name: made[name] for name in made.keys() - given.keys()}))
            for name, line in given.items():
                if name not in added or line.startswith(f"from {TOOLBOX}"):
                    continue
                if _reads_references(line) and name not in read:
                    continue  # a table a Building block hands on, which nothing here reads
                yours[name] = line
                made.pop(name, None)
                for star in found:
                    if star.yours.get(name) == line:
                        del star.yours[name]
    return [star for star in found if star.yours or star.made]


def with_your_names_kept(texts: list[str], module: str, root: Path,
                         beside: Path | None = None) -> list[str]:
    """The texts of one file, with each name of yours that 9's star import gives too imported
    again under it, or beside it where other code comes before it on its line."""
    edits: dict[int, dict[ast.stmt | ast.expr | ast.alias, str]] = {}
    for index, node, yours, _ in star_imports_over_yours(texts, module, root, beside):
        line = texts[index].encode("utf-8").split(b"\n")[node.lineno - 1]
        joined = "; " if line[:node.col_offset].strip() else "\n" + " " * node.col_offset
        edits.setdefault(index, {})[node] = joined.join(
            [ast.unparse(node), *sorted(yours.values())])
    return [edited_python(text, edits[index]) if index in edits else text
            for index, text in enumerate(texts)]


def _with_your_names_or_refused(text: str, module: str, file: str, root: Path) -> str:
    """A table's file or a Building block with your names kept. One the file makes itself is
    refused, as no import gives it back."""
    for _, node, _, made in star_imports_over_yours([text], module, root):
        for name, line in made.items():
            _stop_table_upgrade(
                file, f"{_quoted_line(text, line)} makes {name}, and {ast.unparse(node)} under "
                f"it now gives a {name} of the Toolbox's own.",
                why="The code below the import would read the Toolbox's in place of yours.",
                fix=f"Rename {name} there, everywhere it is used")
    return with_your_names_kept([text], module, root)[0]


def _marks_for_unread_stars(trees: list[ast.Module], module: str, root: Path,
                            beside: Path | None) -> list[tuple[int, int, str]]:
    """The mark at the last star import that brings the Toolbox's names, where the code reads
    one 8.x's never gave and nothing the Upgrade can read gives it: in 8.x it came from a
    library's star import above."""
    nodes = list(ast.walk(ast.Module(trees, [])))
    given = {binding_name(node) for node in nodes}
    unread: list[_StarSource] = []
    above: list[_StarSource] = []
    place = (0, 0)
    for index, tree in enumerate(trees):
        for node in filter(_is_star, _statements_run_on_import(tree.body)):
            given.update(_names_imported(node, module, root, beside=beside))
            for source in _star_sources(node, module, root, beside):
                if source.module == TOOLBOX:
                    above, place = unread.copy(), (index, node.lineno)
                else:
                    unread.append(source)
    names = sorted((_names_new_since(root) & _names_loaded(ast.Module(trees, []))) - given)
    if not names or not above:
        return []
    shown = []
    for source in dict.fromkeys(above):
        star_import = f"`from {source.module} import *`"
        if source.file:
            star_import += f" in {source.file}"
        shown.append(star_import)
    by_name = "import it by name"
    if len(shown) == 1:
        by_name = f"write `from {above[0].module} import {', '.join(names)}`"
    return [(*place, f"In Toolbox 9 this import gives {in_words(names)} too, and 8.x's never "
             f"did. This code reads it, so yours may come from {in_words(shown)}, above it, "
             f"which the Upgrade couldn't read. To keep yours, {by_name} under this import.")]


def marks_for_star_imports(texts: list[str], module: str, root: Path,
                           beside: Path | None = None) -> list[tuple[int, int, str]]:
    """What only the user can mend after a star import of the Toolbox in one file, as (which
    text, line, mark): each name of theirs it now takes the place of, each that a library may
    have given, and each read of a name it no longer gives."""
    marks = []
    for index, node, yours, made in star_imports_over_yours(texts, module, root, beside):
        write = " and ".join(f"`{line}`" for line in sorted(yours.values()))
        for names, step in ((yours, f"write {write} under it"), (made, "rename yours")):
            if names:
                marks.append((index, node.lineno, f"In Toolbox 9 this import gives "
                              f"{in_words(sorted(names))} too, in place of yours. To keep "
                              f"yours, {step}."))
    trees = _trees_of(texts)
    marks += _marks_for_unread_stars(trees, module, root, beside)
    nodes = list(ast.walk(ast.Module(trees, [])))
    if not any(_is_star(node) and node.module == TOOLBOX for node in nodes):
        return marks
    lost = NAMES_TAKEN_OUT.keys() - {binding_name(node) for node in nodes}
    for index, tree in enumerate(trees):
        marks += [(index, node.lineno, f"{node.id}: {NAMES_TAKEN_OUT[node.id]}.")
                  for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id in lost]
    return marks


def reads_no_longer_given(texts: list[str], module: str, root: Path,
                          blocks: dict[str, str]) -> list[tuple[int, int, str, str, str]]:
    """Each table or Database the texts of one file read through a Building block that no
    longer gives it, once `blocks` hold their new text, by path: which text, the line of the
    block's import, the name, the block's module, and the 8.x import that gives it."""
    trees = _trees_of(texts)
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


def reference_tree(text: str, file: str, root: Path, names: dict[str, str],
                   reads: set[str] | None = None) -> ast.Module:
    """Write out what a star import from references/ gives: a Database's, the tables its
    __all__ names, only those in `reads` when it is given, and else only those in `names`, which
    the Upgrade carries; a Table reference's, the names the reference holds. Its table's new
    file holds the logic too, whose names it never gave. A file of yours stays, and so does its
    star import."""
    tree = _upgrade_tree(text, file)
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.names[0].name != "*":
            continue
        if not node.module or not node.module.startswith("references."):
            continue
        database = node.module.removeprefix("references.")
        path = root / project_files.REFERENCE.shown(database)
        if not path.is_file() or is_your_file(database, names, root):
            continue
        if project_files.is_database_module(path):
            given = _tables_a_database_exports(path, node.module, file)
            wanted = reads
            if wanted is None:
                wanted = {name for name in given
                          if _file_it_is_from(database, name, root) in names}
        else:
            given = names_given(node.module, root)
            wanted = {name for name, line in given.items() if name not in _DECISION_LINES
                      and not line.startswith(f"from {TOOLBOX}")}
            wanted |= (reads or set()) - {"Table"}
        node.names = [ast.copy_location(ast.alias(name=name), node)
                      for name in given if name in wanted]
    return tree


def _tables_a_database_exports(path: Path, module: str, file: str) -> list[str]:
    """The names a Database's __all__ lists, which `from references.ops import *` gives."""
    for statement in _upgrade_tree(project_files.python_text(path), path.name).body:
        assignment = one_assignment(statement)
        if not assignment or assignment[0] != "__all__":
            continue
        exports = assignment[1]
        if not isinstance(exports, (ast.List, ast.Tuple)) or not exports.elts:
            continue
        if all(isinstance(item, ast.Constant) and isinstance(item.value, str)
               for item in exports.elts):
            return [item.value for item in exports.elts]
    _stop_table_upgrade(file, f"Name each table you import from {module} "
                        "in place of the star.")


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
    return [f"import {table_module(name)} as {stem}"]


def _is_a_file_or_a_database(name: str, names: dict[str, str], root: Path) -> bool:
    """Whether references/ holds something by this name: a file, or a Database's tables."""
    return ((root / project_files.REFERENCE.shown(name)).is_file()
            or any(split_table_name(table)[0] == name for table in names.values()))


def _check_each_is_in_references(node: ast.Import | ast.ImportFrom, tree: ast.Module,
                                 names: dict[str, str], root: Path, file: str) -> None:
    """Stop for a name `from references import job_events` takes that is no file there and no
    Database: one references/__init__.py, a file of yours, gives, or one nothing gives. A star
    takes each name of that file the code reads."""
    if not isinstance(node, ast.ImportFrom):
        return
    given = names_given(_INIT_FILE, root, every=True)
    others = [alias for alias in node.names
              if not _is_a_file_or_a_database(alias.name, names, root)]
    if _is_star(node):
        others = [ast.alias(name) for name in given if name in _names_loaded(tree)]
    missing = in_words([alias.name for alias in others if alias.name not in given])
    if missing:
        _stop_table_upgrade(
            file, f"references/ has no {missing}: no file and no Database there has that name.",
            fix=f"Import {missing} from the file that holds it, as in `from "
            "references.ops__jobs import jobs`, or take the import out if nothing uses it")
    if others:
        raise _stop_of_the_init_file(others, given, names, file)


def _stop_of_the_init_file(aliases: list[ast.alias], given: dict[str, str],
                           names: dict[str, str], file: str) -> CannotCarry:
    """What stops a file that imports these from references/__init__.py, with the import to
    write for each file that one takes them from. `given` holds what it gives, as names_given
    gives it."""
    by_module: dict[str, list[str]] = {}
    for alias in aliases:
        source = ast.parse(given[alias.name]).body[0]
        module = getattr(source, "module", None) or _INIT_FILE
        name, local = source.names[0].name, binding_name(alias)
        by_module.setdefault(module, []).append(
            name if name == local else f"{name} as {local}")
    defined_there = by_module.pop(_INIT_FILE, [])
    lines = [f"from {module} import {', '.join(taken)}" for module, taken in by_module.items()]
    move_step = []
    if defined_there:
        them = singular_or_plural(len(defined_there), "it", "them")
        move_step = [f"move {in_words(defined_there)} into a file in building_blocks/, and "
                     f"import {them} from there"]
    steps_before_9 = [f"write `{line}`" for line in lines] + move_step
    steps_in_9 = [f"write {new_import_for(line, names)}" for line in lines] + move_step
    imported = in_words([alias.name for alias in aliases])
    return CannotCarry(
        file, f"It imports {imported} from references/__init__.py, a file of yours.",
        f"In place of that import, {in_words(steps_before_9)}",
        "Toolbox 9 has no references/: what reads a table there imports it from the table's "
        "own file.", step_in_9=f"In place of that import, {in_words(steps_in_9)}")


def rewrite_reference_imports(tree: ast.Module, text: str, names: dict[str, str], file: str,
                              root: Path, taken: set[str], own: str = ""
                              ) -> dict[ast.stmt | ast.expr, str]:
    """Edits for Table reference imports in a Building block or a table's code, `text`, which
    `tree` was read from. An import of a file of yours in references/ stays, as the file
    does."""
    edits: dict[ast.stmt | ast.expr, str] = {}
    # In a function or a try, an import may be all there is.
    nothing = dict.fromkeys(ast.walk(tree), "pass") | dict.fromkeys(tree.body, "")
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("references."):
            if is_your_file(node.module.removeprefix("references."), names, root):
                continue
            lines = _from_reference(node, names, own)
        elif _imports_whole_references(node):
            _check_each_is_in_references(node, tree, names, root, file)
            lines = []
            for alias in node.names:
                stem = alias.name.removeprefix("references.")
                if stem in names:
                    lines += _rewrite_module_import(tree, alias, names[stem], own, edits, taken)
                elif is_your_file(stem, names, root) or (
                        isinstance(node, ast.Import) and stem == alias.name):
                    lines.append(_import_of(node, [alias]))
                else:
                    lines += _rewrite_database_import(stem, alias.asname or alias.name, tree,
                                                      text, names, own, edits, taken, file)
        else:
            continue
        edits[node] = ("\n" + " " * node.col_offset).join(lines) or nothing[node]
    return edits


def _imports_whole_references(node: ast.AST) -> bool:
    """Whether code imports files of references/ whole, as `from references import ops` and
    `import references.ops__jobs as ref` do."""
    if isinstance(node, ast.ImportFrom):
        return node.module == "references"
    return isinstance(node, ast.Import) and any(
        alias.name.startswith("references.") for alias in node.names)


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
            lines[index] = lines[index].replace(old, f"from {table_module(name)} import ")
        for block in blocks:
            if tuple(lines[index:index + len(block)]) == tuple(block):
                omitted.update(range(index, index + len(block)))
    return "\n".join(line for i, line in enumerate(lines) if i not in omitted)


def _saved_table_import(tree: ast.Module, table: str
                        ) -> dict[ast.stmt | ast.expr | ast.alias, str]:
    """The edit that has the Table reference import SavedTable for Table, and Table too where
    the only import of it gives it to more than the call that makes `table`. A later import of
    Table is the user's own logic's, such as for a hint."""
    imports = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == TOOLBOX:
            imports += [alias for alias in node.names if alias.name in ("Table", "*")]
    if not imports or imports[0].name == "*":
        return {}
    [first, *others] = imports
    if first.asname:
        return {first: f"SavedTable as {first.asname}"}
    calls_that_make_it = []
    for node in tree.body:
        assignment = one_assignment(node)
        if assignment is None:
            continue
        variable, value = assignment
        if variable == table and isinstance(value, ast.Call):
            calls_that_make_it.append(value.func)
    is_read_too = any(isinstance(node, ast.Name) and node.id == "Table"
                      and node not in calls_that_make_it for node in ast.walk(tree))
    return {first: "SavedTable, Table" if is_read_too and not others else "SavedTable"}


def _table_edits(tree: ast.Module, text: str, saved: bool, taken: set[str],
                 name: str, keeps_seed: bool) -> dict[ast.stmt | ast.expr | ast.alias, str]:
    """Change the table's class, remove SEED unless some code reads it, and expose the Script
    tag Decisions, which TAGS holds: always in the Table reference, and in the logic where a
    script_tag(TAGS[...]) reads it. Any other TAGS of the logic is the user's own."""
    table = split_table_name(name)[1]
    edits = _saved_table_import(tree, table) if saved else {}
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
        elif target == table and _is_table_call(value, tree):
            if isinstance(value.func, ast.Attribute):
                edits[value.func] = f"{ast.unparse(value.func.value)}.{constructor}"
            elif value.func.id == "Table":  # another name for it imports SavedTable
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
    reference = _with_absolute_imports(reference, name)
    logic = with_tables_named(logic, "", name, root)
    logic = _without_its_own_name_again(logic, name)
    _check_one_meaning(reference, logic, name, root)
    text = f"{reference.rstrip()}\n\n{_PART_STARTS}{logic}" if logic else reference
    _upgrade_tree(text, name)
    text = _current_comments(text, name)
    tree = reference_tree(text, name, root, names, reads=names_read(text, name))
    taken = names_in_use(tree)
    edits = rewrite_reference_imports(tree, text, names, name, root, taken, own=name)
    text = rewritten_loads(edited_python(text, edits), names)
    edits = _table_edits(_upgrade_tree(text, name), text, bool(logic), taken, name, keeps_seed)
    written = _imports_first(edited_python(text, edits), name)
    written = _with_your_names_or_refused(written, table_module(name), name, root)
    _upgrade_tree(written, name)
    return written


def block_text(text: str, names: dict[str, str], relative: str, root: Path, *,
               hands_on: bool = True) -> str:
    """The new imports, and the new names of any Database's tables, of a Building block or of a
    file of yours in references/. Its
    project.load calls stay: a run may call the block once for each day (ADR 0022). Unless it
    `hands_on` what it doesn't read itself, a Database's star import leaves only the tables it
    reads."""
    module = ".".join(Path(relative).with_suffix("").parts)
    text = with_tables_named(text, module, relative, root)
    reads = None if hands_on else names_read(text, relative)
    tree = reference_tree(text, relative, root, names, reads=reads)
    taken = names_in_use(tree)
    edits = rewrite_reference_imports(tree, text, names, relative, root, taken)
    written = edited_python(text, edits)
    written = _with_your_names_or_refused(written, module, relative, root)
    _upgrade_tree(written, relative)
    return written


def modules_read(nodes: list[ast.AST], module: str) -> list[str]:
    """Each module that code of `module` may load. Both from building_blocks.x import f and
    from building_blocks import x load x."""
    imports = []
    for node in nodes:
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


def loops_of_imports(planned: dict[str, str]) -> list[list[str]]:
    """A Building block that imported a Table reference now also imports its logic. For each
    table whose imports lead back to it, even through another Building block, the modules from
    it to the last, which imports it; the same modules once, whichever table they start at."""
    imports = {}
    for relative, text in planned.items():
        module = ".".join(Path(relative).with_suffix("").parts)
        imports[module] = modules_read(_upgrade_tree(text, module).body, module)
    loops: dict[frozenset[str], list[str]] = {}
    for table in imports:
        if table.startswith("tables."):
            loop = _way_back_to(table, imports)
            if loop:
                loops.setdefault(frozenset(loop), loop)
    return list(loops.values())


def _way_back_to(table: str, imports: dict[str, list[str]]) -> list[str]:
    """The modules from a table's to one that imports it, each importing the next; [] where none
    of what it imports does. `imports` holds what each module imports, by its name."""
    pending = [[table]]
    visited = set()
    while pending:
        path = pending.pop()
        module = path[-1]
        if module in visited:
            continue
        visited.add(module)
        for dependency in imports[module]:
            if dependency == table:
                return path
            if dependency in imports:
                pending.append([*path, dependency])
    return []


def stop_of_a_loop(path: list[str], files: list[str]) -> CannotCarry:
    """What stops a table whose imports lead back to it, as loops_of_imports gives them. `files`
    are the user's own, one for each module of the path: the file whose import goes on to the
    next, and the last one's back to the table."""
    imported = [shown_in_a_loop(module) for module in [*path[1:], path[0]]]
    links = [f"{file} imports {name}" for file, name in zip(files, imported, strict=True)]
    step = "Move one of these imports inside the function that uses it"
    if path[-1].startswith("building_blocks."):
        block, name = files[-1], shown_in_a_loop(path[0])
        step += (f". If no function in {block} reads {name}, take its import out of {block} "
                 "instead, and write it in the # logic cell of each table that reads it")
    return CannotCarry(
        files[0], f"The imports form a loop. {in_words(links)}.", step,
        "In Toolbox 9 a table's file holds its columns and its logic, so what imports the "
        "table runs its logic's imports too, and Python can't finish a loop of them.")


def shown_in_a_loop(module: str) -> str:
    """A module as the user knows it: a table's name, or a file's path."""
    if module.startswith("tables."):
        return module.removeprefix("tables.")
    return f"{module.replace('.', '/')}.py"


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


def nodes_outside_functions(node: ast.AST) -> Iterator[ast.AST]:
    """The node and what is in it, except the bodies of functions, a lambda's too, which run
    when called."""
    yield node
    body: list[ast.AST] = []
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        body = [*node.body]
    elif isinstance(node, ast.Lambda):
        body = [node.body]
    for child in ast.iter_child_nodes(node):
        if child not in body:
            yield from nodes_outside_functions(child)


def fixed_table_name(call: ast.Call) -> str | None:
    """The table project.load is given, when its name is written out in the call."""
    arguments = [*call.args, *(given.value for given in call.keywords)]
    if len(arguments) != 1 or not isinstance(arguments[0], ast.Constant):
        return None
    name = arguments[0].value
    return name if isinstance(name, str) else None


def rewritten_loads(text: str, names: dict[str, str]) -> str:
    """Import a table's file in place of project.load("mart.team_day") at a file's top. A load
    in a function stays: it reads the table's file again at each call, as in 8.x, so a day
    worked out at that file's top is that call's, where an import would keep the first one's. A
    load whose table the Upgrade can't read stays too, for a mark."""
    tree = ast.parse(text)
    imports = ProjectImports([tree])
    taken = names_in_use(tree)
    lines = text.split("\n")
    edits: dict[ast.stmt | ast.expr, str] = {}
    before: dict[int, list[str]] = {}
    local_names: dict[str, str] = {}
    for statement in tree.body:
        first = first_line_of(statement)
        if lines[first - 1][:statement.col_offset].strip():
            continue  # it shares its line with another statement
        for call in nodes_outside_functions(statement):
            if not isinstance(call, ast.Call) or imports.action(call.func) != "load":
                continue
            table = fixed_table_name(call)
            if table not in names.values():
                continue
            if table not in local_names:
                preferred = table.replace(".", "_")
                local_names[table] = reserve_import_name(preferred, preferred, taken)
                before.setdefault(first, []).append(
                    f"import {table_module(table)} as {local_names[table]}")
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
            lines.append(f"`import {table_module(names[stem])} as {local}`")
        elif stem in names:
            lines.append(f"`from {table_module(names[stem])} import {ast.unparse(alias)}`")
        elif not whole_module and f"{stem}.{alias.name}" in names.values():
            module_in_9 = table_module(f"{stem}.{alias.name}")
            lines.append(f"`from {module_in_9} import {ast.unparse(alias)}`")
        else:
            in_database = [name for name in names.values() if name.startswith(f"{stem}.")]
            if in_database:
                example = in_database[0]
                lines.append(f"`from {table_module(example)} import "
                             f"{split_table_name(example)[1]}`, one such line for each table "
                             f"of {stem} this code reads,")
    return " and ".join(lines) or None


def new_import_for(line: str, names: dict[str, str]) -> str:
    """What to write in 9 in place of an import from references/, such as
    `from references import ops`."""
    return _new_reference_import(ast.parse(line).body[0], names) or f"`{line}`"


# What does in Toolbox 9 what a function of the 8.x project module did, for each 9 has none of.
_ONBOARD = "Use the cells of admin/onboarding.ipynb in its place"
_ON_THE_TABLE = "Import the table from its file in tables/ and call its {} in its place"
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


def project_action_mark(action: str) -> str:
    """What to write in place of a call to the 8.x project module; "" for one 9 keeps."""
    from . import older_calls, project  # both import what imports this file

    if action in older_calls.__all__:
        return ""
    if action == "start":
        return ("In Toolbox 9, start is called on Project itself. Write "
                "`from sqlglot_composer import Project`, then `Project.start()`.")
    if hasattr(project.Project, action):
        return (f"In Toolbox 9, {action} is a method of a Project. Write "
                "`from sqlglot_composer import Project`, then "
                f"`Project(\".\").{action}(...)`, with the path to your Project's folder in "
                "place of the dot.")
    return missing_action_mark(action)


def marks_for_the_setup_cells_names(text: str, from_the_setup_cell: set[str]
                                    ) -> list[tuple[int, str]]:
    """The mark for each function of a table's file that reads a name the old notebook's setup
    cell made, which the file doesn't hold, as (line, mark)."""
    tree = ast.parse(text)
    left_out = from_the_setup_cell.difference(*map(bound_names, tree.body))
    marks = []
    for node in tree.body:
        marks += [(node.lineno, f"The setup cell of the old notebook made {name}, and a "
                   "table's file opens no connection as it is imported. In this function, "
                   "write `from warehouse import query` and call query(...) in place of "
                   f"{name}. Don't add an argument to create(), write() or preview(): the "
                   "Toolbox calls them with none.")
                  for name in sorted(_names_loaded(node) & left_out)]
    return marks


def marks_for_9(texts: list[str], names: dict[str, str]) -> list[tuple[int, int, str]]:
    """What each line that still needs 8.x is to become, as (which text, line, mark). The
    texts are one file's cells, which share their names. Code Python can't read has none."""
    trees = _trees_of(texts)
    imports = ProjectImports(trees)
    marks = []
    for index, tree in enumerate(trees):
        for node in ast.walk(tree):
            line = getattr(node, "lineno", 0)
            new_import = _new_reference_import(node, names)
            if new_import is not None:
                marks.append((index, line, "Toolbox 9 has no references/. Write "
                              f"{new_import} in place of this import."))
            elif isinstance(node, ast.ImportFrom) and node.module == "sqlglot_composer.project":
                for alias in node.names:
                    marks.append((index, line, project_action_mark(alias.name)))
            elif isinstance(node, ast.Attribute):
                action = imports.action(node)
                if action is not None:
                    marks.append((index, line, project_action_mark(action)))
    return [mark for mark in dict.fromkeys(marks) if mark[2]]
