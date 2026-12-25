"""The tables a Toolbox before 9 converted, read again beside their scripts.

An older `convert` turned some scripts into a write() that does something else to the table: it
adds where the script replaces, or puts a value in another column. The Upgrade to 9 keeps each
batch's record and scripts in admin/removed/. `lines_to_settle` reads each script again as
`convert` reads one now, and names each table whose file still does what the older Conversion
got wrong. It reads files alone, and sends nothing, but for one thing: given your `query`, as
project.check(query) gives it, it asks for the columns of each table whose order no script says,
with DESCRIBE, and keeps the answers beside the batches in admin/removed/, so it asks once.

Three things are compared: what the script does (`script_events`), what the older Conversion
made of it, which it kept as `in_dev.hql`, and what the table's file does today. Where the file
no longer does what the Conversion made, you changed it, and it is left alone. Where one of
the three can't be told, such as the order of a table's columns with no CREATE TABLE, the line
says so: no table is passed over as right that wasn't read.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from operator import itemgetter
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from sqlglot import exp

from . import converting, script_events
from .carried import SETTLED_BY, LogicToday, logic_today
from .conversion import dict_as_python, statements_to_convert
from .converting import BatchStatement
from .older_rows import (
    is_right_as_it_is, lines_of_rows_from_before, note_of, to_write_again,
)
from .scripts import conversion_plan
from .. import project, saved_tables
from ..core.describe import Description, describe_table
from ..sql_builder.core.shared import (
    counted, hive_variables_in, in_words, python_literal, singular_or_plural, split_table_name,
)
from ..core.tables import Table
from ..sql_builder.core.writing import sql_text
from ..project_files import table_notebook, table_stem
from ..project_log import logged_rows
from ..project_shared import one_line_message
from ..upgrade_files import (
    BATCH_LIST, BATCH_RECORD, COMPARED, CONVERSION, FRESH, IN_DEV, PROMOTED, STATEMENT,
    batch_folders, content_hash,
)

# The file, beside an Upgrade's batches, that keeps what DESCRIBE gave of their originals.
DESCRIBED = "described.json"

# batch.md's line for a statement: its script, its line there and its first words.
_STATEMENT_LINE = re.compile(
    r"^\d+\. (?P<script>.+?) line (?P<line>\d+), `(?P<words>.*)`: ", re.MULTILINE)
# What a Windows editor may save before a file's first letter, which 8.x read as part of it.
_BYTE_ORDER_MARK = "\ufeff"
# What compare.md says of a table whose rows matched its original's, column by column, and that
# there were rows to match.
_ROWS_MATCHED = re.compile(r"^The Statement and the original give the same rows\b.*"
                           r": [1-9][\d,]* rows? each\.", re.MULTILINE)
# What comes before a script's path in batch.md's first paragraph.
_BEFORE_A_PATH = re.compile(r": |, | and |; ")


# Where the call that makes a table again runs: that cell has each name it uses.
_IN_ITS_CELL = ("run this in the Convert Hive cell of admin/onboarding.ipynb, its connect(...) "
                "filled in, in place of the cell's last line")


class _NotRead(Exception):
    """Why a table can't be read beside its script, as the end of a sentence; the lines that say
    how to make it again, "" where there is no way to; and whether `convert` refuses the
    script as it is."""

    def __init__(self, why: str, make_again: str = "") -> None:
        super().__init__(why)
        self.make_again = make_again


class _OrderNotTold(_NotRead):
    """That nothing on this computer says which column each place of `original` fills: DESCRIBE
    does."""

    def __init__(self, original: str) -> None:
        super().__init__(f"nothing says the order of the columns of {original}")
        self.original = original


@dataclass
class _Scripts:
    """A batch's scripts, and what its call to convert gave: enough to convert them again.
    `described` gives a table the Project holds, in place of DESCRIBE."""

    name: str
    texts: list[tuple[str, str]]
    paths: list[str]
    described: Callable[[str], Description | None]
    database: str = "default"
    dev: str = ""
    rename: dict[str, str] = field(default_factory=dict)
    staging: dict[str, str] = field(default_factory=dict)

    def statements(self) -> list[BatchStatement]:
        """The scripts' statements, as convert reads them."""
        return statements_to_convert(self.call(), self.texts, self.database, self.name,
                                     self.staging, self.described)

    def make_again(self) -> str:
        """How to convert them again, as they are."""
        return (f"To make it again, {_IN_ITS_CELL}. It stops before it writes over a file, and "
                "says what to answer. It carries over what you recorded in the file, such as "
                f"key=, and says what it couldn't:\n    {self.call()}")

    def change_and_make_again(self, refusal: Exception) -> str:
        """How to convert them again where `convert` refuses them: from copies, changed as its
        refusal says."""
        copies = [Path(path).name for path in self.paths]
        copied = in_words([f"{path} to admin/{name}" for path, name in
                           zip(self.paths, copies, strict=True)])
        them = singular_or_plural(len(copies), "the copy", "the copies")
        fix = _fix_of(refusal)
        return (f"To make it again, copy {copied}, and change {them}, never the script. {fix} "
                f"Then {_IN_ITS_CELL}:\n    {replace(self, paths=copies).call()}")

    def call(self) -> str:
        """The call that converts them again."""
        paths = ", ".join(map(python_literal, self.paths))
        given = [python_literal(self.name), f"files=[{paths}]", "query=query"]
        if self.database != "default":
            given.append(f"database={python_literal(self.database)}")
        if self.rename:
            given.append(f"rename={dict_as_python(self.rename)}")
        if self.staging:
            given.append(f"staging={dict_as_python(self.staging)}")
        return f"onboarding.convert({', '.join(given)})"


@dataclass
class _Reading:
    """What a batch's scripts do, read twice: `effects` has each write's query as its script
    has it, and `reads` what each write reads, worked out as convert does. `tables` are the
    Project's."""

    scripts: _Scripts
    names: dict[str, str]
    effects: script_events.ScriptEvents
    reads: script_events.ScriptEvents
    tables: dict[str, Table]


class _OlderBatch:
    """One batch an older convert made, as the Upgrade to 9 kept it in admin/removed/."""

    def __init__(self, root: Path, archive: Path, folder: Path,
                 tables: dict[str, Table], answers: dict[str, Description]) -> None:
        self.root = root
        self.answers = answers  # what DESCRIBE gave, by the original's name in small letters
        self.archive = archive
        self.folder = folder
        self.tables = tables
        self.record = _json_in(folder / BATCH_RECORD)
        self._reading: _Reading | None = None
        self._why_not: _NotRead | None = None

    def originals(self) -> dict[str, str | None]:
        """Each table the batch made, with the table its script writes, or None for a query
        alone, which writes none."""
        return _dict_in(self.record, "originals")

    def described(self, table: str) -> Description | None:
        """A table as DESCRIBE gave it to a check, or as its file in the Project gives it,
        which the older convert wrote from DESCRIBE; None for one with neither. A table this
        batch made has the columns the older convert gave it, which prove nothing."""
        if table.lower() in self.answers:
            return self.answers[table.lower()]
        found = self.tables.get(table)
        if found is None or table in self.originals():
            return None
        columns = {name: kind or "" for name, kind in found._columns.items()}
        return Description(table, columns, partitioned_by=found._partitioned_by)

    def _hashes(self) -> dict[str, object]:
        """Each file the batch wrote, and its hash then."""
        return _dict_in(self.record, "files")

    def _made_as_it_is(self, path: str) -> bool:
        """Whether a table's file, `path` in its conversion/, is the one this batch wrote: into
        its place, or into the batch's fresh/, for you to copy there."""
        kept = self.archive / path
        if not kept.is_file():
            return False
        own = [written for relative, written in self._hashes().items()
               if relative == path or relative.endswith(f"/{FRESH}/{path}")]
        return content_hash(kept.read_bytes()) in own

    def made_the_hive_of(self, name: str) -> bool:
        """Whether the Hive a table's logic was built from is this batch's."""
        folder = f"tables/{table_stem(name)}/{CONVERSION}"
        return (self._made_as_it_is(f"{folder}/{IN_DEV}")
                and self._made_as_it_is(f"{folder}/{STATEMENT}"))

    def made_the_notebook_of(self, name: str) -> bool:
        """Whether the batch wrote a table's notebook, not only a fresh copy beside yours."""
        return table_notebook(table_stem(name)) in self._hashes()

    def what_it_reads(self) -> str:
        """A hash of all its reading depends on in its folder and its scripts, so that a
        reading is kept until one changes."""
        contents = [repr((self.record, self.answers)).encode()]
        try:
            contents.append(self._batch_list().encode())
            for name in self._scripts_listed():
                path = self._path_of(name)
                contents += [path.as_posix().encode(), path.read_bytes()]
        except _NotRead as why:
            contents.append(str(why).encode())
        return hashlib.sha256(repr(contents).encode()).hexdigest()

    def reading(self) -> _Reading:
        """The batch's scripts read again, once. Raises _NotRead where they can't be."""
        if self._why_not is not None:
            raise self._why_not
        if self._reading is None:
            try:
                self._reading = self._read_again()
            except _NotRead as why:
                self._why_not = why
                raise
        return self._reading

    def _read_again(self) -> _Reading:
        texts, paths = [], []
        for name, first_words in self._scripts_listed().items():
            path = self._path_of(name)
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            if not _holds_the_same_statements(text, first_words):
                raise _NotRead(f"its script, {name}, has changed since it was converted")
            texts.append((name, text))
            paths.append(self._shown(path))
        self._check_writes_are_there(texts)
        scripts = _Scripts(self.folder.name, texts, paths, self.described)
        try:
            self._note_what_convert_was_given(scripts)
            names, effects = _events_of(scripts, with_history=True)
            _, reads = _events_of(scripts, with_history=False)
            reads.settle()
        # Each refusal says in its own words what convert can't turn into one write().
        except (converting.ConversionRefused, ValueError) as refusal:
            raise _NotRead(f"convert now stops at its script. {_what_and_why(refusal)}",
                           scripts.change_and_make_again(refusal)) from refusal
        return _Reading(scripts, names, effects, reads, self.tables)

    def _check_writes_are_there(self, texts: list[tuple[str, str]]) -> None:
        """Refuse scripts that no longer hold a write as the batch converted it, whole."""
        in_scripts: set[str] = set()
        for _, text in texts:
            in_scripts |= _statements_alone(text)
        for name in self.originals():
            path = f"tables/{table_stem(name)}/{CONVERSION}/{STATEMENT}"
            if not self._made_as_it_is(path):
                continue  # Another batch's, or a Pivot filter's answer wrote it again.
            written = (self.archive / path).read_text(encoding="utf-8")
            if not _statements_alone(written) <= in_scripts:
                said = "its script" if len(texts) == 1 else "one of its scripts"
                raise _NotRead(f"{said}, {in_words([each for each, _ in texts], 'or')}, "
                               "has changed since it was converted")

    def _batch_list(self) -> str:
        path = self.folder / BATCH_LIST
        if not path.is_file():
            raise _NotRead(f"{self._shown(path)}, which names its script, isn't there")
        return path.read_text(encoding="utf-8")

    def _scripts_listed(self) -> dict[str, list[str]]:
        """Each script batch.md lists, with the first words of each statement, in the order
        the script has them. A FROM with several INSERTs has a line for each."""
        found: dict[str, list[tuple[int, str]]] = {}
        for each in _STATEMENT_LINE.finditer(self._batch_list()):
            words = _on_one_line(each["words"].removesuffix("..."))
            statement = (int(each["line"]), words)
            own = found.setdefault(each["script"], [])
            if statement not in own:
                own.append(statement)
        if not found:
            raise _NotRead(f"{self._shown(self.folder / BATCH_LIST)} lists no statement")
        listed = {}
        for script, statements in found.items():
            statements.sort(key=itemgetter(0))
            listed[script] = [words for _, words in statements]
        return listed

    def _path_of(self, name: str) -> Path:
        """Where a script is now: in the batch's own folder, or the path batch.md's first
        paragraph gives, which the Upgrade may have moved to the archive."""
        kept = self.folder / "scripts" / name
        if kept.is_file():
            return kept
        sentence = self._batch_list().partition("\n## ")[0]
        for found in re.finditer(re.escape(name) + r"(?=[,.;\s]|$)", sentence):
            for before in _BEFORE_A_PATH.finditer(sentence, 0, found.end()):
                written = sentence[before.end():found.end()]
                for path in (self.archive / written, self.root / written):
                    if path.is_file():
                        return path
        raise _NotRead(f"its script, {name}, isn't where "
                       f"{self._shown(self.folder / BATCH_LIST)} says")

    def _shown(self, path: Path) -> str:
        if path.is_relative_to(self.root):
            return path.relative_to(self.root).as_posix()
        return path.as_posix()

    def _note_what_convert_was_given(self, scripts: _Scripts) -> None:
        """Work out the database=, rename= and staging= of the older call, which its record
        leaves out, from the names of the tables it made."""
        scripts.dev = split_table_name(next(iter(self.originals())))[0]
        statements, originals = self._read_in_its_database(scripts)
        made = {original for original in originals.values() if original}
        for table, choice in converting.staging_tables(statements).items():
            if choice == converting.FOLD and table in made:
                scripts.staging[table] = converting.KEEP
            if choice == converting.KEEP and table not in made:
                scripts.staging[table] = converting.FOLD
        names = converting.dev_names(statements, scripts.dev, {})
        for name, original in originals.items():
            short = split_table_name(name)[1]
            if original and names.get(original) not in (None, name):
                scripts.rename[original] = short
        queries = [each.table for each in statements if each.kind == converting.QUERY]
        unnamed = [table for table in queries if names[table] not in originals]
        own_names = [split_table_name(name)[1] for name, original in originals.items()
                     if original is None and name not in names.values()]
        if len(unnamed) == len(own_names) == 1:
            scripts.rename[unnamed[0]] = own_names[0]

    def _read_in_its_database(self, scripts: _Scripts
                              ) -> tuple[list[BatchStatement], dict[str, str | None]]:
        """The scripts' statements, and the batch's originals as they name them, once the
        Database of the names they write without one is found: the first in which they write
        each table the batch made, and read none that is nowhere in the Project."""
        folders = sorted(path.name for path in (self.root / project.TABLES).glob("*/")
                         if path.is_dir())
        recorded = sorted(split_table_name(original)[0]
                          for original in self.originals().values() if original)
        found = None
        for database in dict.fromkeys(["default", *recorded, *folders]):
            statements = converting.batch_statements(
                scripts.texts, database, f"{database}.{scripts.name}", scripts.described)
            written = {each.table for each in statements if each.table}
            originals = self._originals_named_now(written, database)
            if originals is None:
                continue
            read: set[str] = set()
            for each in statements:
                read |= set(each.reads)
            is_whole = all((self.root / project.table_file_path(table)).is_file()
                           for table in read - written)
            if found is None or is_whole:
                scripts.database, found = database, (statements, originals)
            if is_whole:
                break
        if found is None:
            raise _NotRead("its script names its tables otherwise than the older Toolbox "
                           "recorded them", scripts.make_again())
        return found

    def _originals_named_now(self, written: set[str], database: str
                             ) -> dict[str, str | None] | None:
        """Each table the batch made, with the table its script writes, as the script is read
        now; None where it doesn't write them all. An older Toolbox read past a USE, so a
        table named after one is recorded in `database`, the call's own."""
        originals: dict[str, str | None] = {}
        for name, original in self.originals().items():
            table = original
            if original and original.lower() not in written:
                recorded_in, short = split_table_name(original.lower())
                same = [each for each in written if split_table_name(each)[1] == short]
                if recorded_in != database or len(same) != 1:
                    return None
                table = same[0]
            originals[name] = table.lower() if table else None
        return originals

    def hive_kept(self, dev: str) -> str:
        """The write the older Conversion built a table's logic from, as Hive; "" where it
        isn't there."""
        return self._conversion_file(dev, IN_DEV)

    def compare_kept(self, dev: str) -> str:
        """What the older Toolbox wrote of a table's compare with its original; "" where it
        made none."""
        return self._conversion_file(dev, COMPARED)

    def _conversion_file(self, dev: str, name: str) -> str:
        path = self.archive / "tables" / table_stem(dev) / CONVERSION / name
        if not path.is_file():
            return ""
        return path.read_text(encoding="utf-8")


def _what_and_why(refusal: Exception) -> str:
    """What `convert` can't do with a script and why, with no full stop."""
    if isinstance(refusal, converting.ConversionRefused):
        return f"convert {refusal.what}: {refusal}".rstrip(".")
    return one_line_message(refusal).rstrip(".")


def _fix_of(refusal: Exception) -> str:
    """What to change in a copy of a script `convert` refuses, as a sentence."""
    if isinstance(refusal, converting.ConversionRefused):
        fix = refusal.fix
    else:
        found = re.search(r"Usual fix:\s*(.+)", str(refusal))
        fix = found[1] if found else "Change what that names"
    return f"{fix[:1].upper()}{fix[1:].rstrip('.')}."


def _on_one_line(text: str) -> str:
    """Text as batch.md writes it, its blanks one space each, with no byte order mark."""
    return " ".join(text.replace(_BYTE_ORDER_MARK, "").split())


def _statements_alone(text: str) -> set[str]:
    """Each statement of a script, its comments left out."""
    return {_on_one_line(converting.without_comments(statement))
            for _, statement in converting.split_statements(text.replace(_BYTE_ORDER_MARK, ""))}


def _holds_the_same_statements(text: str, first_words: list[str]) -> bool:
    """Whether a script still holds the statements batch.md lists by their `first_words`, in
    their order, and no other. An older Toolbox split some comments off as statements, so a
    statement may have more than one line there, but never none."""
    text = text.replace(_BYTE_ORDER_MARK, "")
    script, starts, end = _on_one_line(text), [], 0
    for words in first_words:
        start = script.find(words, end)
        if start < 0:
            return False
        starts.append(start)
        end = start + len(words)
    begun = 0
    for _, statement in converting.split_statements(text):
        written = _on_one_line(statement)
        end = script.index(written, begun) + len(written)
        if not any(begun <= start < end for start in starts):
            return False
        begun = end
    return True


def _events_of(scripts: _Scripts, *, with_history: bool
               ) -> tuple[dict[str, str], script_events.ScriptEvents]:
    """Each table's name in dev, and what the scripts do to it. `with_history`, a write that
    keeps the newest version of each row is read as its script has it, its table's own rows
    too."""
    statements = scripts.statements()
    if with_history:
        for each in statements:
            if each.newest is not None:
                converting.read_history_again(each, scripts.database)
    names, ordered = conversion_plan(scripts.call(), statements, scripts.dev, scripts.rename)
    script_events.mark_next_runs(ordered, [
        table for table, choice in scripts.staging.items() if choice == converting.KEEP])
    return names, script_events.ScriptEvents(ordered, scripts.database)


# --- What the table's file does today ---------------------------------------------------------


def _rows_kept_by(select: exp.Select) -> exp.Expression:
    """What tells the rows of one SELECT of a script from another's: all but what it selects,
    each table by no name, as the same table has another in dev."""
    rows = select.copy()
    rows.set("expressions", [exp.Star()])
    rows.set("with_", None)
    for table in list(rows.find_all(exp.Table)):
        table.replace(exp.to_table("a_table"))
    return _without_tables(rows)


def _rows_of(write: BatchStatement) -> list[exp.Expression]:
    """What tells the rows of each SELECT of one write of a script; none for one sqlglot can't
    read."""
    if write.tree is None:
        return []
    return [_rows_kept_by(each)
            for each in converting.selects_stacked(converting.query_of(write))]


def _without_tables(node: exp.Expression) -> exp.Expression:
    """A part of a query with no table's name before a column's, to compare with another."""
    copied = node.copy()
    for column in copied.find_all(exp.Column):
        column.set("table", None)
        column.set("db", None)
    return copied


# --- Which value a column is given ------------------------------------------------------------


@dataclass
class _Value:
    """The value a SELECT gives a column: its tree with no table's name in it, and, for each
    column it reads, its name and the source it is from, "" where the query doesn't say."""

    tree: exp.Expression
    columns: list[tuple[str, str]]

    def is_the_same_as(self, other: _Value) -> bool:
        return self.tree == other.tree and self.reads_the_same_as(other)

    def reads_the_same_as(self, other: _Value) -> bool:
        """Whether both read the same columns, however each works its value out. A column with
        no source named is one that no other source has, so its name alone tells it."""
        ours, theirs = sorted(self.columns), sorted(other.columns)
        if [name for name, _ in ours] != [name for name, _ in theirs]:
            return False
        return all(source == beside or not source or not beside
                   for (_, source), (_, beside) in zip(ours, theirs, strict=True))


def _named_in(select: exp.Select, column: str) -> exp.Expression | None:
    """The value a SELECT gives a column, by its name; None for none."""
    for item in select.expressions:
        if item.alias_or_name.lower() == column.lower():
            return item.unalias()
    return None


def _value_given(select: exp.Select, column: str, sources: dict[str, str]) -> _Value | None:
    """The value a SELECT gives a column, each table's alias read as `sources` has it; None
    for none."""
    found = _named_in(select, column)
    if found is None:
        return None
    columns = [(each.name.lower(), sources.get(each.table.lower(), ""))
               for each in found.find_all(exp.Column)]
    tree = _without_tables(found)
    for name in tree.find_all(exp.Identifier):
        name.set("this", name.this.lower())
        name.set("quoted", False)
    return _Value(tree, columns)


def _sources_of(select: exp.Select, others: exp.Select,
                name_of: Callable[[exp.Table], str]) -> dict[str, str]:
    """Each alias in a SELECT and what it reads, to compare with those of `others`: a table by
    its name, where both SELECTs read the same ones, each once; else each source by its
    place, as one table read twice, or a query, has no name to tell it by."""
    named = []
    for each in (select, others):
        names = [name_of(source) if isinstance(source, exp.Table) else ""
                 for source in converting.sources_read(each)]
        named.append(names)
    ours, theirs = named
    by_name = "" not in ours and len(set(ours)) == len(ours) and sorted(ours) == sorted(theirs)
    found = {}
    for place, source in enumerate(converting.sources_read(select)):
        found[source.alias_or_name.lower()] = ours[place] if by_name else f"source {place}"
    return found


def _stacks_in(tree: exp.Expression) -> list[list[exp.Select]]:
    """The SELECTs of each UNION, INTERSECT or EXCEPT within a tree, those of one inside
    another with the other's."""
    return [converting.selects_stacked(each) for each in tree.find_all(exp.SetOperation)
            if not isinstance(each.find_ancestor(exp.SetOperation, exp.Select, exp.CTE),
                              exp.SetOperation)]


def _without_backticks(value: exp.Expression) -> str:
    """A value as Hive, each name as it is said."""
    plain = value.copy()
    for name in plain.find_all(exp.Identifier):
        name.set("quoted", False)
    return sql_text(plain)


def _is_moved(in_script: _Value, made: _Value | None, today: _Value) -> bool:
    """Whether a file gives a column another value than its script does, as the older
    Conversion had it. One you changed to read what the script reads isn't, however you wrote
    it, nor one that reads neither's columns."""
    if today.is_the_same_as(in_script):
        return False
    if made is None or today.is_the_same_as(made):
        return True
    if today.reads_the_same_as(in_script) and not in_script.reads_the_same_as(made):
        return False
    return today.reads_the_same_as(made)


# --- What differs ----------------------------------------------------------------------------


class _Compared:
    """One converted table: what its script does, what the older Conversion made of it, and
    what its file does today, `file` its write()'s tree."""

    def __init__(self, name: str, original: str, reading: _Reading,
                 made: exp.Insert | None, today: LogicToday, file: exp.Insert,
                 made_as: str) -> None:
        self.name = name  # the table's own, in dev or prod
        self.made_as = made_as  # its name when it was converted, in dev
        self.original = original
        self.reading = reading
        self.made = made if made is not None else file
        self.today = today
        self.file = file
        self.effect = reading.effects.effect_on(original)
        # Why its columns couldn't be compared, where they couldn't; and whether nothing gives
        # their order.
        self.not_told: list[str] = []
        self.is_order_told = True
        # Each column given another value than its script gives it: its place in a UNION, the
        # column, and the two values, as Hive.
        self.swapped: list[tuple[int, str, str, str]] = []

    def faults(self) -> list[str]:
        """What the file does that its script doesn't, each as a sentence's middle."""
        if not self.effect.pieces():
            return []
        return [*self._adds_or_replaces(), *self._other_writes(), *self._partitions_kept(),
                *self._other_columns(), *self._own_rows(), *self._other_rows_read(),
                *self._tables_read_past_a_use(), *self._set_values()]

    def _first_emptying(self) -> script_events.Emptying | None:
        """What empties the Partitions the first write fills, or the table."""
        first = self.effect.state.fills[0]
        for each in self.effect.state.emptied:
            if each.by is not first.write and first.rows.is_within(each.region):
                return each
        return None

    def _adds_or_replaces(self) -> list[str]:
        first = self.effect.pieces()[0]
        overwrites = bool(self.file.args.get("overwrite"))
        is_as_made = overwrites == bool(self.made.args.get("overwrite"))
        # Nothing in a script says how the rows of a query alone are saved: your WRITE does.
        if first.kind == converting.QUERY or not is_as_made:
            return []
        if self.effect.replaces and not overwrites:
            emptied = self._first_emptying()
            if emptied is None:
                return [f"each run adds its rows again, where your script, at {first.where()}, "
                        "replaces them"]
            what = "the table" if emptied.is_whole() else "their Partition"
            ordered = self.reading.effects.ordered
            # A DROP at the script's end empties the table for the next run.
            is_after = ordered.index(emptied.by) > ordered.index(first)
            when = "after it" if is_after else "first"
            return [f"each run adds its rows again, where your script empties {what} {when}, "
                    f"at {emptied.by.where()}"]
        if overwrites and not self.effect.replaces:
            held = "the rows of each Partition it fills"
            if not converting.insert_partitions(first):
                held = "every row of the table"
            return [f"each run replaces {held}, where your script, at {first.where()}, adds to "
                    "them"]
        last = self.effect.emptied_last
        if last is not None and last.is_whole() and not overwrites:
            return ["each run adds its rows again, where your script empties the table after "
                    f"it, at {last.by.where()}"]
        return []

    def _other_writes(self) -> list[str]:
        """A write the script takes out again that is still in write(), or one that isn't."""
        made = [_rows_kept_by(each) for each in converting.selects_saved(self.made)]
        if len(converting.selects_saved(self.file)) != len(made):
            return []
        effects, pieces = self.reading.effects, self.effect.pieces()
        in_script = sum(len(_rows_of(each)) for each in pieces)
        found = []
        rows_left = [_rows_of(each) for each in pieces]
        for write in converting.writes_to(effects.ordered, self.original):
            rows = _rows_of(write)
            is_made = bool(rows) and all(each in made for each in rows)
            if is_made and write not in pieces and rows not in rows_left:
                found.append(f"it saves the rows of the write at {write.where()}, which your "
                             "script doesn't leave there")
            if rows and not is_made and write in pieces and len(made) < in_script:
                found.append(f"it leaves out the rows of the write at {write.where()}")
        return found

    def _partitions_kept(self) -> list[str]:
        kept = self.reading.effects.partitions_kept(self.original)
        last = self.effect.emptied_last
        if last is not None and converting.insert_partitions(self.effect.pieces()[0]):
            kept = [*kept, last]
        if not kept:
            return []
        said = []
        for each in kept:
            which = f"those with {each.region.in_words()}"
            if each.is_whole():
                which = "every Partition"
            said.append(f"{which} at {each.by.where()}")
        return [f"it keeps rows your script takes out: your script empties {in_words(said)}, "
                "and write() replaces only the Partitions it fills"]

    def _other_columns(self) -> list[str]:
        """Hive fills a table, and joins a UNION's branches, by position; an older Conversion
        did by name."""
        pieces = self.effect.pieces()
        known = converting.known_table(self.reading.effects.ordered, self.original)
        if known is None:
            self._note_order_not_told(pieces)
        if self.today.kept_whole:
            return []  # Its Hive is the script's own, which fills by position.
        self._write_stars_out(pieces, known)
        moves, before = [], 0
        total = sum(len(converting.selects_stacked(converting.query_of(each)))
                    for each in pieces)
        for piece in pieces:
            stack = converting.selects_stacked(converting.query_of(piece))
            for move in piece.names_elsewhere:
                branch, _, column = move
                place = max(branch - 1, 0)
                if self._is_moved_in(stack[place], (branch, column), [
                        self._saved_at(tree, before + place, total)
                        for tree in (self.made, self.file)]):
                    moves.append(move)
            moves += [move for move in piece.names_in_unions
                      if self._is_moved_in_a_union(piece, move)]
            before += len(stack)
        if not moves:
            return []
        return ["it fills its columns by name, where Hive fills them by position"]

    def swapped_in_a_table(self) -> str:
        """Which value your script puts in each column, beside the one this file puts there,
        and how to choose; "" where none differs."""
        rows = [("column", "your script puts", "this file puts")]
        for branch, column, in_script, in_file in dict.fromkeys(self.swapped):
            where = f" (branch {branch} of its UNION)" if branch else ""
            rows.append((f"{column}{where}", in_script, in_file))
        if len(rows) == 1:
            return ""
        widths = [max(map(len, column)) for column in zip(*rows, strict=True)]
        lines = []
        for row in rows:
            cells = [cell.ljust(width) for cell, width in zip(row, widths, strict=True)]
            lines.append(f"    {' | '.join(cells).rstrip()}")
        shown = "\n".join(lines)
        return (f"Column by column:\n{shown}\nHive fills by position, so the original, "
                f"{self.original}, holds what your script puts there. This file is right only "
                "if the script's author put the columns in the wrong order by mistake. ")

    def _note_order_not_told(self, pieces: list[BatchStatement]) -> None:
        """Keep, for a table with no CREATE TABLE, that nothing on this computer says which
        column each place fills. An INSERT that lists its columns says it."""
        given = []
        for piece in pieces:
            if piece.misfit:
                self.not_told.append(
                    f"DESCRIBE {self.original} gives the columns {in_words(piece.misfit)}, and "
                    f"the write at {piece.where()} doesn't fit them: {piece.why_it_misfits}")
                return
            if piece.kind == converting.INSERT and not piece.listed_columns:
                selects = converting.selects_stacked(converting.query_of(piece))
                given.append(converting.names_given_by(selects[0]) if selects else [])
        if not given:
            return
        names = given[0]
        is_told = bool(names) and all(names) and "*" not in names
        if is_told and len(set(names) - set(converting.insert_partitions(pieces[0]))) == 1:
            return  # One column has one place.
        self.is_order_told = False

    def _write_stars_out(self, pieces: list[BatchStatement], known: Description | None
                         ) -> None:
        """Have each `*` of the script name the columns it stands for, by the Project's tables,
        and keep each that can't."""
        # A `*` is written out from the names alone, so each type may be any.
        types = {name: dict.fromkeys(table._columns, "string")
                 for name, table in self.reading.tables.items()}
        for original, dev in self.reading.names.items():
            created = converting.known_table(self.reading.effects.ordered, original)
            if created is not None:
                types[original] = dict.fromkeys(created.columns, "string")
            elif dev in types:
                types[original] = types[dev]
        converting.write_stars_by_place(pieces, known, types)
        for piece in pieces:
            by_place = []
            for stack in _stacks_in(piece.tree):
                by_place += stack
            if known is not None and piece.kind == converting.INSERT:
                by_place += converting.selects_stacked(converting.query_of(piece))
            unknown = {id(select) for select in
                       converting.selects_with_unknown_stars(piece, types)}
            if any(id(select) in unknown for select in by_place):
                self.not_told.append(
                    f"it selects *, at {piece.where()}, and which columns it stands "
                    "for couldn't be worked out")

    def _saved_at(self, tree: exp.Insert, place: int, total: int) -> list[exp.Select]:
        """The SELECT of an INSERT at a place among those it saves, where it saves as many as
        its script, `total`; each it holds where it doesn't, as none is known to be it."""
        saved = converting.selects_saved(tree)
        if len(saved) == total:
            return [saved[place]]
        return list(tree.find_all(exp.Select))

    def _is_moved_in_a_union(self, piece: BatchStatement, move: tuple[int, str, str]) -> bool:
        """Whether the file has a move of one branch of a UNION, which may be inside another
        query, in the same branch of its own UNION."""
        branch, _, column = move
        in_script = _stacks_in(piece.tree)
        for number, stack in enumerate(in_script):
            if len(stack) < branch or _named_in(stack[branch - 1], column) is None:
                continue
            branches = [self._branches_beside(tree, stack, number, len(in_script), branch)
                        for tree in (self.made, self.file)]
            if self._is_moved_in(stack[branch - 1], (branch, column), branches):
                return True
        return False

    def _branches_beside(self, tree: exp.Insert, stack: list[exp.Select], number: int,
                         count: int, branch: int) -> list[exp.Select]:
        """The branch of a tree's UNION that is the script's UNION `stack`, its `number`th of
        `count`: the one that reads the same rows, or has its place; each branch of as many
        where none is known to be it."""
        stacks = _stacks_in(tree)
        rows = list(map(_rows_kept_by, stack))
        same = [each for each in stacks if list(map(_rows_kept_by, each)) == rows]
        if not same and len(stacks) == count and len(stacks[number]) == len(stack):
            same = [stacks[number]]
        if same:
            return [each[branch - 1] for each in same]
        every_branch = []
        for each in stacks:
            every_branch += each
        return every_branch

    def _is_moved_in(self, select: exp.Select, place: tuple[int, str],
                     beside: list[list[exp.Select]]) -> bool:
        """Whether the file gives a column another value than a SELECT of the script does.
        `place` is the column, after its branch of a UNION, 0 for none.
        `beside` has the SELECTs that may be that one, as the older Conversion made it and in
        the file. With several, one that gives the value may be another, so it isn't told."""
        branch, column = place
        in_made, in_file = beside
        if len(in_made) != len(in_file):
            in_made = [None] * len(in_file)
        found = []
        for older, today in zip(in_made, in_file, strict=True):
            sources = _sources_of(select, today, self._name_in_dev)
            in_script = _value_given(select, column, sources)
            given = self._value_in_dev(today, column, select)
            if given is not None:
                made = self._value_in_dev(older, column, select)
                found.append(_is_moved(in_script, made, given))
        if not found or any(found) and not all(found):
            self.not_told.append(
                f"write() no longer has the SELECTs of its script, so the value it gives "
                f"{column} couldn't be compared")
            return False
        if any(found):
            values = [_named_in(each, column) for each in (select, in_file[found.index(True)])]
            if len(converting.sources_read(select)) == 1:
                values = map(_without_tables, values)
            values = [_without_backticks(value) for value in values]
            self.swapped.append((branch, column, *values))
        return any(found)

    def _value_in_dev(self, select: exp.Select | None, column: str,
                      in_script: exp.Select) -> _Value | None:
        """The value a SELECT of the dev table's Hive gives a column, beside its script's."""
        if select is None:
            return None
        return _value_given(select, column,
                            _sources_of(select, in_script, self._name_in_dev))

    def _name_in_dev(self, table: exp.Table) -> str:
        """The name in dev, with no Database, of a table a script reads, or the dev table's
        Hive: a prod copy reads the same names in its own Database."""
        name = converting.full_table_name(table, self.reading.scripts.database)
        return split_table_name(self.reading.names.get(name, name))[1]

    def _own_rows(self) -> list[str]:
        """The rows its last run left, which its script reads and its file doesn't."""
        found = []
        read, database = converting.tables_read(self.file), self.reading.scripts.database
        own = [each for each in self.effect.pieces()
               if converting.reads_itself(each, database)]
        read_then = converting.tables_read(self.made)
        if own and self.name not in read and self.made_as not in read_then:
            found.append(f"it no longer reads its own rows, as your script does at "
                         f"{own[0].where()}, so each run loses the rows of the runs before")
        for original, at in self.reading.reads.originals_read_for_good(self.original).items():
            if original in read:
                found.append(f"it reads {original}, the original, for good, where your script, "
                             f"at {at.where()}, reads the rows its last run left there")
        return found

    def _other_rows_read(self) -> list[str]:
        """A table written twice, read in between: the file reads what the last write left."""
        reading, found = self.reading, []
        read = converting.tables_read(self.file)
        for piece in reading.reads.pieces_of(self.original):
            for table in dict.fromkeys(each.table for each in piece.folded):
                then = {(each.script, each.line) for each in piece.folded
                        if each.table == table}
                at_the_end = {(each.script, each.line)
                              for each in reading.effects.pieces_of(table)}
                dev = reading.names.get(table)  # None for one whose rows a WITH holds
                if dev and then != at_the_end and self._name_beside(dev) in read:
                    found.append(f"it reads the rows {dev} holds once your whole script has "
                                 f"run, where your script, at {piece.where()}, reads the rows "
                                 "it holds by then")
        return found

    def _tables_read_past_a_use(self) -> list[str]:
        """A table named with no Database after a USE, which an older Toolbox read past: its
        file reads the one of that name in another Database."""
        found = []
        read, read_then = converting.tables_read(self.file), converting.tables_read(self.made)
        for piece in self.effect.pieces():
            for table in piece.reads:
                named_then = f"{self.reading.scripts.database}.{split_table_name(table)[1]}"
                if (table not in read and named_then not in piece.reads
                        and named_then in read & read_then):
                    found.append(f"it reads {named_then}, where your script, at "
                                 f"{piece.where()}, reads {table}, after its USE")
        return found

    def _name_beside(self, dev: str) -> str:
        """Another table of the batch, in this table's own Database."""
        return f"{split_table_name(self.name)[0]}.{split_table_name(dev)[1]}"

    def _set_values(self) -> list[str]:
        """A SET value the file spells otherwise than its script, or gives to a query that has
        another there."""
        found = []
        pieces = self.effect.pieces()
        first = self.reading.effects.values_set_before(pieces[0])
        for name, value in first.items():
            sent = self.today.values_set().get(name, "")
            if sent and sent != value and "".join(sent.split()) == "".join(value.split()):
                found.append(f"it sets {name.removeprefix('hiveconf:')} to {sent}, where your "
                             f"script sets {value}")
        if self.today.kept_whole and len(pieces) == 1:
            return found
        still_read = hive_variables_in(self.today.hive)
        for piece in pieces[1:]:
            values = self.reading.effects.values_set_before(piece)
            for name in hive_variables_in(piece.text):
                if name in still_read and values.get(name) != first.get(name):
                    found.append(
                        f"it gives {name.removeprefix('hiveconf:')} the value "
                        f"{first.get(name)} everywhere, where your script gives the write at "
                        f"{piece.where()} the value {values.get(name)}")
        return found


# --- The lines -------------------------------------------------------------------------------


def _is_settled(path: Path, name: str) -> bool:
    """Whether a table's file was made by this convert, or holds the line that says it is right
    as it is."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except SyntaxError:
        return False
    made_now = (ast.get_docstring(tree) or "").startswith(f"{name}, converted from ")
    return made_now or is_right_as_it_is(path)


def _archives(root: Path) -> list[Path]:
    """Each folder an Upgrade to 9 kept older batches in."""
    return sorted((root / "admin" / "removed").glob("*-upgrade_9.0"))


def has_older_batches(root: Path) -> bool:
    """Whether a Project holds what an Upgrade to 9 kept of tables an older convert made."""
    return bool(_archives(root))


def _older_batches(root: Path, tables: dict[str, Table]) -> Iterable[_OlderBatch]:
    for archive in _archives(root):
        answers = _answers_kept(archive)
        for folder in batch_folders(archive):
            yield _OlderBatch(root, archive, folder, tables, answers)


def _answers_kept(archive: Path) -> dict[str, Description]:
    """What DESCRIBE gave an earlier check, by each table's name in small letters."""
    answers = {}
    for name in _json_in(archive / DESCRIBED):
        kept = _dict_in(_json_in(archive / DESCRIBED), name)
        columns, partitions = kept.get("columns"), kept.get("partitioned_by")
        if isinstance(columns, dict) and isinstance(partitions, list):
            answers[name] = Description(name, columns, partitioned_by=partitions)
    return answers


def _keep_answer(archive: Path, given: Description) -> None:
    kept = _json_in(archive / DESCRIBED) | {given.name.lower(): {
        "columns": given.columns, "partitioned_by": given.partitioned_by}}
    (archive / DESCRIBED).write_text(json.dumps(kept, indent=1) + "\n", encoding="utf-8")


@dataclass
class _Converted:
    """A table an older convert made: the batch it was made in, or None where several name it
    and nothing says which; the table its script writes, or None for a query alone; and its
    name in dev, which a prod copy of it has another beside."""

    batch: _OlderBatch | None
    made_as: str


def _tables_converted(root: Path, tables: dict[str, Table]) -> dict[str, _Converted]:
    """Each table the older batches made, and each prod copy of one, by its name."""
    batches = list(_older_batches(root, tables))
    named_by: dict[str, list[_OlderBatch]] = {}
    for batch in batches:
        for name in batch.originals():
            named_by.setdefault(name, []).append(batch)
    found = {name: _Converted(_maker_of(root, name, own), name)
             for name, own in named_by.items()}
    for archive in dict.fromkeys(batch.archive for batch in batches):
        for prod, entry in _json_in(archive / PROMOTED).items():
            dev = _dict_in({"entry": entry}, "entry").get("dev")
            if dev in named_by:
                found[prod] = found[dev]
    return found


def _maker_of(root: Path, name: str, batches: list[_OlderBatch]) -> _OlderBatch | None:
    """The batch a table was made in, of those that name it: 8.x kept a table that was there
    and put what a second batch converted in that batch's fresh/, though both record it. It is
    the one whose Hive the table's logic was built from; of several with the same Hive, the
    last that wrote the table's notebook. None where nothing tells."""
    found = ([each for each in batches if each.made_the_hive_of(name)]
             or [each for each in batches if each.made_the_notebook_of(name)])
    if len(found) > 1:
        found = [each for each in found if each.made_the_notebook_of(name)]
    if len(found) < 2:
        return found[0] if found else None
    fresh = f"/{FRESH}/{table_notebook(table_stem(name))}"
    for row in reversed(logged_rows(root)):
        for each in found:
            call = f"convert({python_literal(each.folder.name)}"
            if call in row["what"] and fresh not in row["what"]:
                return each
    return None


def _json_in(path: Path) -> dict[str, object]:
    """What a record the older Toolbox kept holds; nothing for one that is gone or damaged, so
    its tables are said to have none."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def _dict_in(record: dict[str, object], name: str) -> dict[str, object]:
    """The dictionary a record holds by a name; an empty one where it holds none."""
    found = record.get(name)
    return found if isinstance(found, dict) else {}


def _tables_with_no_record(root: Path) -> set[str]:
    """Each table an older convert made whose batch's record isn't kept."""
    return {path.parents[1].name.replace("__", ".", 1)
            for path in (root / "admin" / "removed").glob(
                f"*-upgrade_9.0/tables/*/{CONVERSION}/{STATEMENT}")}


class _Said(NamedTuple):
    """What reading a table says: its line, "" for a table that is right; or `original`, the
    table whose columns' order it waits for, which one line says of them all."""

    line: str
    original: str = ""


class ToSettle(NamedTuple):
    """What waits for you among the tables an older convert made: a line for each, but one for
    all that wait for their columns' order; and how many tables that is."""

    lines: list[str]
    count: int


# What the last check of each table read, as a hash, and what it said, so that a check run
# again, in the same notebook, reads only what changed.
_LAST_SAID: dict[tuple[Path, str], tuple[str, _Said]] = {}


def lines_to_settle(root: Path, tables: list[Table],
                    query: Callable[[str], pd.DataFrame] | None = None) -> ToSettle:
    """What to settle of a Project's `tables`, as its files give them: each that an older
    convert made and that does something else than its script, or that can't be read beside it,
    with what it does, and the call that makes it again. None for one you have settled. Given
    `query`, it asks for the columns of each table whose script doesn't say their order, and
    reads that table again."""
    said = _read_beside_their_scripts(root, tables)
    stopped: dict[str, str] = {}
    waiting = sorted({each.original for each in said.values() if each.original})
    if waiting and query is not None:
        stopped = _ask_for_columns(root, waiting, query)
        said = _read_beside_their_scripts(root, tables)
    lines = [each.line for each in said.values() if each.line]
    waiting_files = {project.table_file_path(name): each.original
                     for name, each in said.items() if each.original}
    if waiting_files:
        lines.append(_line_of_those_waiting(waiting_files, stopped))
    count = sum(any(each) for each in said.values())
    rows = lines_of_rows_from_before(root, tables)
    return ToSettle([*lines, *rows], count + len(rows))


def notes_of_rows_from_before(root: Path, tables: list[Table], names: Iterable[str]
                              ) -> dict[str, str]:
    """What the log is to hold of each table of `names` that convert is about to make again and
    that a check names, and of each prod copy of one, by the table's name."""
    said = _read_beside_their_scripts(root, tables)
    converted = _tables_converted(root, {table._name: table for table in tables})
    notes = {}
    for name in names:
        if name not in said or not any(said[name]):
            continue
        made = converted.get(name)
        original = None
        if made is not None and made.batch is not None:
            original = made.batch.originals().get(made.made_as)
        notes[name] = note_of(original)
        for prod, copy in converted.items():
            if prod != name and copy.made_as == name and prod in said and any(said[prod]):
                notes[prod] = note_of(original, name)
    return notes


def _ask_for_columns(root: Path, originals: list[str], query: Callable[[str], pd.DataFrame]
                     ) -> dict[str, str]:
    """Send DESCRIBE of each original and keep its answer beside each Upgrade's batches; why
    it gave none, by the original, where it stopped."""
    stopped = {}
    for original in originals:
        try:
            given = describe_table(original, query, "project.check(query)")
        # Your query can raise any type, and the other tables are still checked.
        except Exception as error:  # noqa: BLE001
            stopped[original] = (f"{type(error).__name__}: "
                                 f"{one_line_message(error).rstrip('.')}")
            continue
        for archive in _archives(root):
            _keep_answer(archive, given)
    return stopped


def _line_of_those_waiting(files: dict[str, str], stopped: dict[str, str]) -> str:
    """The one line of every table that waits for its original's columns, `files` each with
    the original; `stopped` says why DESCRIBE gave none, where it was asked."""
    weren_t = singular_or_plural(len(files), "wasn't", "weren't")
    them = singular_or_plural(len(files), "it", "them")
    tables = counted(len(files), "converted table")
    line = (f"{tables} {weren_t} checked against the script an older Toolbox converted "
            f"{them} from: {in_words(list(files))}. Hive fills a table's columns by "
            "position, and nothing in this Project says their order. ")
    if not stopped:
        return (f"{line}{_IN_THE_WORKBENCH}, run project.check(query): it asks your warehouse "
                f"for that order with DESCRIBE, and checks {them} for you.")
    whys = in_words([f"{original} ({why})" for original, why in stopped.items()])
    return (f"{line}DESCRIBE gave none for {whys}. Fix what that names, then run "
            f"project.check(query) in admin/workbench.ipynb again. If a table is right, add "
            f"the line {SETTLED_BY} = True to its file.")


def _read_beside_their_scripts(root: Path, tables: list[Table]) -> dict[str, _Said]:
    """What reading each table an older convert made says, by its name, but for one you have
    settled."""
    by_name = {table._name: table for table in tables}
    converted, no_record = _tables_converted(root, by_name), _tables_with_no_record(root)
    in_project = _tables_in(root, tables)
    found = {}
    for table in tables:
        name = table._name
        relative = project.table_file_path(name)
        if (not isinstance(table, saved_tables.SavedTable)
                or name not in converted and name not in no_record
                or _is_settled(root / relative, name)):
            continue
        made, today = converted.get(name), logic_today(table)
        what_it_reads = "no record"
        if made is not None and made.batch is not None:
            what_it_reads = f"{made.batch.what_it_reads()} {made.batch.hive_kept(made.made_as)}"
            what_it_reads += made.batch.compare_kept(made.made_as)
        read = hashlib.sha256(repr((in_project, what_it_reads, today)).encode()).hexdigest()
        before, said = _LAST_SAID.get((root, name), ("", _Said("")))
        if before != read:
            said = _said_of(name, relative, made, today)
            _LAST_SAID[root, name] = (read, said)
        found[name] = said
    return found


def _tables_in(root: Path, tables: list[Table]) -> list[object]:
    """What a reading takes from the Project's other tables: each file there, and the columns
    of each table."""
    paths = sorted(path.as_posix() for path in (root / project.TABLES).glob("*/*.py"))
    return [paths, [(table._name, table._columns, table._partitioned_by) for table in tables]]


def _said_of(name: str, relative: str, made: _Converted | None, today: LogicToday) -> _Said:
    """What to say of one table, whatever stops its reading."""
    try:
        if made is None:
            raise _NotRead("the record of its batch in admin/removed/ is gone or damaged")
        if made.batch is None:
            raise _NotRead("more than one batch in admin/removed/ names it, or one that kept "
                           "the file you had, so which script it was made from isn't known")
        return _Said(_line_of_faults(name, relative, made, today))
    except _OrderNotTold as waits:
        return _Said("", waits.original)
    # Whatever stops one table's reading, the Upgrade and the other tables go on.
    except Exception as error:  # noqa: BLE001
        why = error
        if not isinstance(error, _NotRead):
            why = _NotRead(f"reading the two stopped with {type(error).__name__}: "
                           f"{one_line_message(error).rstrip('.')}")
    line = (f"{relative} wasn't checked against the script an older Toolbox converted "
            f"it from: {why}. {_KEEP}")
    if why.make_again:
        line = (f"{line} {why.make_again}\n{_ROWS_STAY}, and project.check() then says what to "
                "run.")
    return _Said(line)


# How a table that is right is settled, and one that isn't is made again.
_KEEP = f"If the table is right, add the line {SETTLED_BY} = True to that file."
_ROWS_STAY = ("That mends its code alone. The rows already saved stay as they are until they "
              "are written again")
_IN_THE_WORKBENCH = "In admin/workbench.ipynb, once its connect(...) is filled in"


def _line_of_faults(name: str, relative: str, made: _Converted, today: LogicToday) -> str:
    """What one table's file does that its script doesn't, and the call to run; "" for
    nothing."""
    reading = made.batch.reading()
    make_again = reading.scripts.make_again()
    by_name = {dev: original for original, dev in reading.names.items()}
    original = by_name.get(made.made_as)
    if original is None:
        raise _NotRead(_why_not_written(made, reading), make_again)
    file = converting.one_insert(today.hive)
    if today.why_not or file is None:
        raise _NotRead(today.why_not or "its write() isn't one INSERT", make_again)
    hive_made = made.batch.hive_kept(made.made_as)
    try:
        compared = _Compared(name, original, reading, converting.one_insert(hive_made), today,
                             file, made.made_as)
        faults = compared.faults()
    except converting.ConversionRefused as refusal:
        raise _NotRead(f"convert now stops at its script. {_what_and_why(refusal)}",
                       reading.scripts.change_and_make_again(refusal)) from refusal
    if not faults and not compared.is_order_told and not _matched_its_original(
            made.batch.compare_kept(made.made_as)):
        raise _OrderNotTold(original)
    if not faults and compared.not_told:
        raise _NotRead(compared.not_told[0], make_again)
    if not faults:
        return ""
    line = (f"{relative} doesn't do what the script an older Toolbox converted it from does: "
            f"{'. Also, '.join(faults)}. {compared.swapped_in_a_table()}{_KEEP}")
    table = reading.tables[name]
    is_whole = (compared.effect.replaces and not table._partitioned_by and not any(
        converting.reads_itself(each, reading.scripts.database)
        for each in compared.effect.pieces()))
    rows = to_write_again(table, original, is_whole=is_whole, first=set()).in_words()
    if name != made.made_as:
        return (f"{line} It is the prod copy of {made.made_as}, so once that one is right, run "
                f"project.table({python_literal(made.made_as)}).promote() in "
                f"admin/workbench.ipynb. {_ROWS_STAY}. {rows}")
    if not any(each.kind in converting.MAKES and each.table == original
               for each in reading.reads.ordered):
        return (f"{line} The call below makes no {name} any more, as the tables that "
                "read it hold its rows in their own query: once they are made again, delete "
                f"that file. {make_again}")
    return f"{line} {make_again}\n{_ROWS_STAY}. {rows}"


def _matched_its_original(compare: str) -> bool:
    """Whether a table's compare.md found the rows of its original in it, each column beside
    the one of its name, so no value is in another column."""
    return (_ROWS_MATCHED.search(compare) is not None
            and "The Statement and the original give different rows" not in compare)


def _why_not_written(made: _Converted, reading: _Reading) -> str:
    """Why the script no longer makes a table: most often, it builds it under a temporary
    name, which convert now passes over."""
    original = made.batch.originals()[made.made_as]
    for each in reading.effects.ordered:
        if each.note == converting.RENAMED and each.table == original:
            renamed = converting.full_table_name(each.tree.find(exp.AlterRename).this,
                                                 reading.scripts.database)
            last = reading.names.get(renamed, renamed)
            return (f"at {each.where()}, its script renames {original} to {renamed}, so "
                    f"convert now makes {last} in its place. Once that one is made, delete "
                    "this file")
    return f"its script writes no {made.made_as}"
