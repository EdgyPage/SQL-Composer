"""The tables a Toolbox before 9 converted, read again beside their scripts.

An older `convert` turned some scripts into a write() that does something else to the table: it
adds where the script replaces, puts a value in another column, or has lost a piece of the Hive,
such as the length of a CAST to VARCHAR(10). The Upgrade to 9 keeps each
batch's record and scripts in admin/removed/. `lines_to_settle` reads each script again as
`convert` reads one now, and names each table whose file still does what the older Conversion
got wrong. It reads files alone, and sends nothing, unless it is given your `query`, as
project.check(query) gives it. Then it asks, with DESCRIBE, for the columns of each original
whose order or types no script says, and keeps those answers beside the batches in
admin/removed/, so it asks once. It asks for those of each converted table each time, to hold
them beside its file's.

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
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace
from decimal import Decimal
from operator import itemgetter
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from sqlglot import exp
from sqlglot.errors import SqlglotError

from . import converting, script_events
from .carried import SETTLED_BY, LogicToday, logic_today
from .conversion import dict_as_python, statements_to_convert
from .converting import BatchStatement
from .older_rows import (
    FromBefore, columns_given_by, columns_of_originals, is_right_as_it_is,
    line_of_other_columns, lines_of_rows_from_before,
)
from .scripts import conversion_plan
from .. import project, saved_tables
from ..core.describe import Description, describe_table
from ..sql_builder.core.hive_types import (
    FLOATS, NUMBER_RANKS, WHOLE_NUMBERS, hive_type_name, is_ordered, is_type_change_allowed,
    type_with_its_sizes,
)
from ..sql_builder.core.shared import (
    counted, hive_variables_in, in_words, python_literal, singular_or_plural, split_table_name,
    with_article,
)
from ..core.tables import Table
from ..sql_builder.core.writing import is_an_operator, sql_text
from ..project_files import files_importing, runs_loading, table_notebook, table_stem
from ..project_log import logged_rows
from ..project_shared import one_line_message
from ..upgrade_files import (
    BATCH_LIST, BATCH_RECORD, COMPARED, CONVERSION, FRESH, IN_DEV, PROMOTED, STATEMENT,
    batch_folders, content_hash,
)

# The file, beside an Upgrade's batches, that keeps what DESCRIBE gave of their originals.
DESCRIBED = "described.json"

# The folder of a batch's own that holds the scripts it was given as text, or a copy you put
# there.
SCRIPTS = "scripts"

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


@dataclass(frozen=True)
class _Gone:
    """A script that isn't where its batch.md, `listed_in`, says: its `path` there, and that
    folder where it isn't there either, "" where it is. A copy in the batch's own folder,
    `copy_into`, is read too."""

    path: str
    folder: str
    listed_in: str
    copy_into: str


class _ScriptsGone(_NotRead):
    """That the scripts a batch was made from, `gone`, were moved away."""

    def __init__(self, gone: tuple[_Gone, ...]) -> None:
        super().__init__(f"{in_words([each.path for each in gone])} can't be found")
        self.gone = gone


class _ColumnsNotTold(_NotRead):
    """That nothing on this computer says which column each place of `original` fills, or of
    what type one is: DESCRIBE does."""

    def __init__(self, original: str) -> None:
        super().__init__(f"nothing says the order and the types of the columns of {original}")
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
                if path is None:
                    contents.append(repr(self._gone(name)).encode())
                else:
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
        listed = self._scripts_listed()
        gone = tuple(self._gone(name) for name in listed if self._path_of(name) is None)
        if gone:
            raise _ScriptsGone(gone)
        for name, first_words in listed.items():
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
        """Refuse scripts that no longer hold a write as the batch converted it, whole. A query
        alone was kept with the queries of its staging tables in its WITH, which no statement
        of its script has."""
        in_scripts: set[str] = set()
        for _, text in texts:
            in_scripts |= _statements_alone(text)
        for name, original in self.originals().items():
            path = f"tables/{table_stem(name)}/{CONVERSION}/{STATEMENT}"
            if original is None or not self._made_as_it_is(path):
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

    def _path_of(self, name: str) -> Path | None:
        """Where a script is now: in the batch's own folder, or the path batch.md's first
        paragraph gives, which the Upgrade may have moved to the archive. None where it is in
        neither."""
        kept = self.folder / SCRIPTS / name
        if kept.is_file():
            return kept
        sentence = self._batch_list().partition("\n## ")[0]
        for found in _places_of(name, sentence):
            for before in _BEFORE_A_PATH.finditer(sentence, 0, found.end()):
                written = sentence[before.end():found.end()]
                for path in (self.archive / written, self.root / written):
                    if path.is_file():
                        return path
        return None

    def _gone(self, name: str) -> _Gone:
        """A script _path_of doesn't find, with the path batch.md's first paragraph gives it:
        what stands there after the script before it, or after the colon."""
        sentence = self._batch_list().partition("\n## ")[0]
        ends = []  # where each other script's path ends
        for each in self._scripts_listed():
            if each != name:
                ends += [found.end() for found in _places_of(each, sentence)]
        written = name
        for found in _places_of(name, sentence):
            colon = sentence.find(": ", 0, found.end())
            start = max([colon, *[end for end in ends if end <= found.start()]])
            before = re.compile(r":?,?;?\s*(?:and\s+)?").match(sentence, start)
            written = sentence[before.end():found.end()]
        folders = [(root / written).parent for root in (self.archive, self.root)]
        is_there = any(folder.is_dir() for folder in folders)
        return _Gone(written, "" if is_there else Path(written).parent.as_posix(),
                     self._shown(self.folder / BATCH_LIST),
                     f"{self._shown(self.folder / SCRIPTS)}/")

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


def _places_of(name: str, sentence: str) -> Iterator[re.Match[str]]:
    """Each place batch.md's first paragraph names a script, at its path's end."""
    return re.finditer(re.escape(name) + r"(?=[,.;\s]|$)", sentence)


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


def _variables_left_in(file: exp.Expression, today: exp.Expression) -> set[str]:
    """Each variable a CTE of a file reads where the CTE of its name that convert makes today
    has a value in its place: the one its staging table was filled with."""
    read_today = {cte.alias.lower(): hive_variables_in(sql_text(cte.this))
                  for cte in today.find_all(exp.CTE)}
    found: set[str] = set()
    for cte in file.find_all(exp.CTE):
        name = cte.alias.lower()
        if name in read_today:
            found |= hive_variables_in(sql_text(cte.this)).keys() - read_today[name].keys()
    return found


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


# --- Hive an older convert misread -----------------------------------------------------------

# The operators the older convert wrote in Python, whose brackets Python kept.
_WROTE_IN_PYTHON = (exp.Add, exp.Sub, exp.Mul, exp.Div)


def _joins_values(node: exp.Expression | None) -> bool:
    """Whether a part of a query is an operator, but for AND and OR, which join conditions."""
    return is_an_operator(node) and not isinstance(node, exp.Connector)


def _tree_to_compare(node: exp.Expression) -> exp.Expression:
    """A part of a query to compare with another: each name in small letters with no table's
    before it, and no brackets, as the tree itself says what they group."""
    tree = _without_tables(node)
    for name in tree.find_all(exp.Identifier):
        name.set("this", name.this.lower())
        name.set("quoted", False)
    while isinstance(tree, exp.Paren):
        tree = tree.this.copy()
    for brackets in list(tree.find_all(exp.Paren)):
        brackets.replace(brackets.this)
    return tree


def _with_brackets_lost(node: exp.Expression) -> exp.Expression:
    """A calculation as Hive reads it with no brackets round each part the older convert kept as
    Hive, which Python dropped."""
    text = node.copy()
    in_its_text: set[int] = set()  # brackets inside a part kept as Hive, which has them still
    for brackets in list(text.find_all(exp.Paren)):
        inner = brackets.unnest()
        if (id(brackets) in in_its_text or isinstance(inner, _WROTE_IN_PYTHON)
                or not _joins_values(inner)):
            continue
        in_its_text.update([id(each) for each in inner.find_all(exp.Paren)])
        brackets.replace(inner)
    try:
        [select] = converting.read_hive(f"SELECT {sql_text(text)}")
    except SqlglotError:
        return node
    return select.expressions[0]


def _sorted_by(ordered: exp.Ordered) -> tuple[exp.Expression, bool]:
    """What one part of an ORDER BY sorts by, a number there as the column at that place, and
    whether it sorts down."""
    by, select = ordered.this, ordered.parent.parent
    if isinstance(by, exp.Literal) and by.is_int and isinstance(select, exp.Select):
        for item in select.expressions[int(by.this) - 1:int(by.this)]:
            by = exp.column(item.alias_or_name)
    return _tree_to_compare(by), bool(ordered.args.get("desc"))


def _chooses_rows(ordered: exp.Ordered) -> bool:
    """Whether an ORDER BY changes which rows a query gives, or a value in one: a window's, or
    one with a LIMIT."""
    order = ordered.parent
    return (isinstance(order.parent, exp.Window)
            or order.parent is not None and order.parent.args.get("limit") is not None)


class _Misread:
    """What one write of a script says that an older convert lost, `script` and `file` the
    trees of the script's write and of what the file's write() sends. A loss is said only where
    the file has the older convert's reading, and nowhere the script's: where you put it right,
    it isn't said. `cuts_nothing` has the ids of the script's casts that can cut none of their
    values."""

    def __init__(self, script: exp.Expression, file: exp.Expression, where: str,
                 cuts_nothing: set[int]) -> None:
        self.script = script
        self.file = file
        self.where = f"your script, at {where},"
        self.cuts_nothing = cuts_nothing

    def faults(self) -> list[str]:
        """Each as a sentence's middle."""
        return [*self._casts(), *self._brackets(), *self._nulls(), *self._last_values(),
                *self._numbers_worked_out(), *self._long_numbers(), *self._lookups(),
                *self._repeats()]

    def _casts(self) -> list[str]:
        """CAST(x AS VARCHAR(3)), sent as CAST(x AS STRING), which cuts nothing."""
        found = []
        sent = {_tree_to_compare(each) for each in self.file.find_all(exp.Cast)}
        for cast in self.script.find_all(exp.Cast):
            if not converting.cuts_text(cast) or id(cast) in self.cuts_nothing:
                continue
            uncut = cast.copy()
            uncut.set("to", exp.DataType.build("text"))
            if _tree_to_compare(uncut) in sent and _tree_to_compare(cast) not in sent:
                found.append(f"it casts {sql_text(cast.this)} to a STRING, which cuts nothing, "
                             f"where {self.where} casts it to {sql_text(cast.to)}, which cuts "
                             f"one longer than {converting.letters_kept(cast)} letters")
        return found

    def _brackets(self) -> list[str]:
        """20 * (x DIV 20), sent as 20 * x DIV 20."""
        found = []
        wholes: dict[int, exp.Expression] = {}
        for brackets in self.script.find_all(exp.Paren):
            whole = brackets.parent
            while _joins_values(whole) or isinstance(whole, exp.Paren):
                if _joins_values(whole):
                    wholes[id(whole)] = whole
                whole = whole.parent
        if not wholes:
            return []
        sent = {_tree_to_compare(each) for each in self.file.walk() if _joins_values(each)}
        for whole in wholes.values():
            lost = _with_brackets_lost(whole)
            if _tree_to_compare(lost) in sent and _tree_to_compare(whole) not in sent:
                found.append(f"it works out {sql_text(lost)}, where {self.where} has the "
                             f"brackets of {sql_text(whole)}")
        return found

    def _nulls(self) -> list[str]:
        """ORDER BY x NULLS LAST, sent as ORDER BY x."""
        found = []
        sent: dict[tuple[exp.Expression, bool], set[str]] = {}
        for ordered in self.file.find_all(exp.Ordered):
            sent.setdefault(_sorted_by(ordered), set()).add(converting.nulls_moved(ordered))
        for ordered in self.script.find_all(exp.Ordered):
            moved = converting.nulls_moved(ordered)
            if moved and _chooses_rows(ordered) and sent.get(_sorted_by(ordered)) == {""}:
                found.append(f"it sorts by {sql_text(ordered.this)} without the {moved} "
                             f"{self.where} has, so it may keep another row")
        return found

    def _last_values(self) -> list[str]:
        """LAST_VALUE(x) with an ORDER BY and no ROWS, sent with the whole group's ROWS."""
        found = []
        sent: dict[exp.Expression, set[bool]] = {}
        for window in self.file.find_all(exp.Window):
            sent.setdefault(_tree_to_compare(window.this), set()).add(
                converting.stops_at_its_row(window))
        for window in self.script.find_all(exp.Window):
            if (converting.stops_at_its_row(window)
                    and sent.get(_tree_to_compare(window.this)) == {False}):
                found.append(f"its {sql_text(window.this)} gives the last value of the whole "
                             f"group, where {self.where} gives no ROWS, which stops at the row "
                             "itself")
        return found

    def _numbers_sent(self) -> set[str]:
        return {each.this for each in self.file.find_all(exp.Literal) if not each.is_string}

    def _numbers_worked_out(self) -> list[str]:
        """1 - 0.07, sent as 0.9299999999999999."""
        found, sent = [], self._numbers_sent()
        for node in self.script.walk():
            if not converting.works_out_decimals(node):
                continue
            value = converting.value_worked_out(node)
            if value is None:
                continue
            in_python, exactly = value
            written = repr(abs(in_python))
            if written in sent and Decimal(written) != abs(exactly):
                found.append(f"it has {written}, as Python works it out, where {self.where} "
                             f"has {sql_text(node)}, which Hive works out exactly")
        return found

    def _long_numbers(self) -> list[str]:
        """90000000000000000.25, sent as 9e+16."""
        found, sent = [], self._numbers_sent()
        for number in self.script.find_all(exp.Literal):
            if not converting.is_not_a_float(number):
                continue
            written = repr(float(number.this))
            if written in sent and number.this not in sent:
                found.append(f"it has {written}, where {self.where} has {number.this}")
        return found

    def _lookups(self) -> list[str]:
        """A CASE that names one value twice, sent with what its last WHEN gives."""
        found = []
        sent: dict[exp.Expression, list[dict[object, str]]] = {}
        for case in self.file.find_all(exp.Case):
            if converting.is_a_lookup(case):
                gives = {value: sql_text(whens[0][1])
                         for value, whens in converting.whens_by_value(case).items()}
                sent.setdefault(_column_of_lookup(case), []).append(gives)
        for case in self.script.find_all(exp.Case):
            if not converting.is_a_lookup(case):
                continue
            for value, whens in converting.whens_by_value(case).items():
                (first, gives), (last, gives_last) = whens[0], whens[-1]
                in_file = {each.get(value) for each in sent.get(_column_of_lookup(case), [])}
                right, wrong = sql_text(gives), sql_text(gives_last)
                if right != wrong and wrong in in_file and right not in in_file:
                    found.append(
                        f"its CASE gives {wrong} for {sql_text(first)}, where {self.where} has "
                        f"two WHENs for it, {sql_text(first)} and then {sql_text(last)}: Hive "
                        f"takes the first, which gives {right}")
        return found

    def _repeats(self) -> list[str]:
        """EXCEPT ALL and INTERSECT ALL, sent as EXCEPT and INTERSECT."""
        found = []
        sent = list(self.file.find_all(exp.Except, exp.Intersect))
        for node in self.script.find_all(exp.Except, exp.Intersect):
            alike = [each for each in sent if type(each) is type(node)]
            if (converting.keeps_repeats(node) and alike
                    and not any(map(converting.keeps_repeats, alike))):
                kind = node.key.upper()
                found.append(f"it has {kind}, which gives each row once, where {self.where} "
                             f"has {kind} ALL, which counts its repeats")
        return found


def _column_of_lookup(case: exp.Case) -> exp.Expression:
    """What a CASE that is_a_lookup looks up."""
    return _tree_to_compare(case.this or case.args["ifs"][0].this.this)


# --- What differs ----------------------------------------------------------------------------


class _Compared:
    """One converted table: what its script does, what the older Conversion made of it, and
    what its file does today, `file` its write()'s tree."""

    def __init__(self, name: str, original: str, reading: _Reading,
                 made: exp.Insert | None, today: LogicToday, file: exp.Insert,
                 made_as: str, *, rows_matched: bool) -> None:
        self.name = name  # the table's own, in dev or prod
        self.made_as = made_as  # its name when it was converted, in dev
        # Whether an older compare found the rows of its query in its original, as they are.
        self.rows_matched = rows_matched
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
        # Whether only the original tells if the file has its columns, or cuts a value of one.
        self.are_columns_untold = False
        # Each column given another value than its script gives it: its place in a UNION, the
        # column, and the two values, as Hive.
        self.swapped: list[tuple[int, str, str, str]] = []

    def faults(self) -> list[str]:
        """What the file does that its script doesn't, each as a sentence's middle."""
        if not self.effect.pieces():
            return []
        return [*self._adds_or_replaces(), *self._other_writes(), *self._partitions_kept(),
                *self._other_columns(), *self._columns_left_out(), *self._other_types(),
                *self._cut_by_a_stack(), *self._own_rows(),
                *self._other_rows_read(), *self._tables_read_past_a_use(), *self._set_values(),
                *self._values_set_twice(), *self._misread_hive()]

    def _misread_hive(self) -> list[str]:
        """Each piece of its script's Hive the older convert misread, and the file still has
        so."""
        found = []
        for piece in self.effect.pieces():
            if piece.tree is not None:
                found += _Misread(piece.tree, self.file, piece.where(),
                                  self._casts_that_cut_nothing(piece)).faults()
        return list(dict.fromkeys(found))

    def _casts_that_cut_nothing(self, piece: BatchStatement) -> set[int]:
        """The casts to VARCHAR(n) of one of the script's writes, by their ids, that cut none of
        its values: each is as short by its type, or its column in the file cuts it as much."""
        may_cut: dict[exp.Expression, bool] = {}
        for cast, may in converting.sized_casts(piece, self._types_known()):
            key = _tree_to_compare(cast)
            may_cut[key] = may_cut.get(key, False) or may
        found = self._casts_its_columns_cut(piece)
        for cast in piece.tree.find_all(exp.Cast):
            if not may_cut.get(_tree_to_compare(cast), True):
                found.add(id(cast))
        return found

    def _casts_its_columns_cut(self, piece: BatchStatement) -> set[int]:
        """The casts to VARCHAR(n), by their ids, that are a whole column of the script's write
        whose column in the file is a VARCHAR(n) too, or a shorter one: Hive cuts what is saved
        there. None where the write takes repeats out, as it compares its rows before that."""
        query = converting.query_of(piece)
        if any(each.args.get("distinct") for each in query.find_all(exp.Select,
                                                                    exp.SetOperation)):
            return set()
        kinds = list(_own_columns(columns_given_by(self.reading.tables[self.name])).values())
        found = set()
        for select in converting.selects_stacked(query):
            if any(map(converting.is_star, select.expressions)):
                continue  # A * is one item and fills several columns.
            for item, kind in zip(select.expressions, kinds, strict=False):
                cast = item.unalias().unnest()
                sizes = re.fullmatch(r"(?:var)?char\((\d+)\)", hive_type_name(kind))
                if (isinstance(cast, exp.Cast) and converting.cuts_text(cast) and sizes
                        and int(sizes[1]) <= converting.letters_kept(cast)):
                    found.add(id(cast))
        return found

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
        if (self.file.args.get("overwrite")
                and converting.target_of(self.file).args.get("partition") is None):
            return []  # The file's table has no Partitions, so its write() replaces every row.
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

    def _columns_left_out(self) -> list[str]:
        """The original's columns the file has none for: an older Conversion gave a table only
        those its INSERT lists."""
        first, described = self.effect.pieces()[0], self._original_described()
        if not first.listed_columns or self._is_created():
            return []
        if described is None:
            self.are_columns_untold = True
            return []
        given = _own_columns(columns_given_by(self.reading.tables[self.name]))
        left_out = [name for name in _own_columns(described) if name not in given]
        if not left_out or first.misfit:
            return []
        return [f"it has no {in_words(left_out)}, which the original, {self.original}, has, "
                "NULL where your INSERT doesn't list it"]

    def _is_created(self) -> bool:
        """Whether a CREATE TABLE of the script gives the table's columns and types, which an
        older Conversion took as they are."""
        return converting.create_of(self.reading.effects.ordered, self.original) is not None

    def _original_described(self) -> Description | None:
        return self.reading.scripts.described(self.original)

    def _other_types(self) -> list[str]:
        """The columns whose types in the file cut a value, or round it otherwise, than those of
        the original do: an older Conversion gave COALESCE(amount, 0) the type of its 0, an
        int."""
        if self._is_created():
            return []
        given = _own_columns(columns_given_by(self.reading.tables[self.name]))
        described = self._original_described()
        held = {} if described is None else _own_columns(described)
        kind_of_write = self.effect.pieces()[0].kind
        in_script, numbers_typed = self._types_in_the_script(), self._numbers_typed()
        from_a_typed_decimal = self._columns_from_a_typed_decimal()
        found = []
        for (name, kind), its_name, name_there in zip(
                given.items(), _names_beside(given, in_script), _names_beside(given, held),
                strict=True):
            types = _ColumnTypes(kind, held.get(name_there, ""), in_script.get(its_name, ""),
                                 numbers_typed.get(its_name, ()),
                                 its_name in from_a_typed_decimal)
            if not kind or types.are_right():
                continue  # A type the file leaves out, or one that holds each number typed.
            is_guessed = (kind_of_write not in (converting.INSERT, converting.QUERY)
                          and types.is_a_guess())
            if (not types.there and kind_of_write != converting.INSERT and not is_guessed
                    and not types.is_open()):
                # The table a CREATE ... AS makes has its query's types.
                types = types._replace(there=types.saved)
            if types.differ(rows_matched=self.rows_matched):
                found.append(f"{name} is {with_article(kind)} here and "
                             f"{with_article(types.there)} there")
            if not types.are_told() and (is_guessed or types.is_whole() or (
                    kind_of_write == converting.CREATE_AS and types.is_open())):
                self._note_type_not_told(name, kind, is_described=described is not None)
        if not found:
            return []
        there = f"the original, {self.original}, has"
        if kind_of_write == converting.QUERY:
            there = "your query gives"
        return [f"it gives a column another type than {there}, so a value may be cut, or "
                f"rounded otherwise: {'; '.join(found)}"]

    def _cut_by_a_stack(self) -> list[str]:
        """The columns whose values an older Conversion's UNION ALL of the script's INSERTs cut
        to one type, where each INSERT alone casts its own to the table's."""
        pieces = self.effect.pieces()
        known = (converting.known_table(self.reading.effects.ordered, self.original)
                 or self._original_described())
        given = converting.types_given_by_place(pieces, known, self._types_known())
        cut = converting.columns_a_stack_cuts(pieces, given, only_told=True)
        branches = []
        if isinstance(self.file, exp.Insert):
            branches = [each.expressions
                        for each in converting.selects_stacked(self.file.expression)]
        found = []
        for place, column in enumerate(given[0] if cut else {}):
            its_values = [items[place].unalias() for items in branches if place < len(items)]
            if column in cut and not any(isinstance(each, exp.Cast) for each in its_values):
                kinds = in_words(list(dict.fromkeys(str(own[column]) for own in given)))
                found.append(
                    f"it stacks your script's INSERTs with UNION ALL, where Hive gives "
                    f"{column} one type for {kinds}, which cuts a value or makes it NULL")
        return found

    def _types_in_the_script(self) -> dict[str, str]:
        """The type Hive gives each column of the rows the script writes, "" for one nothing
        tells, worked out from the Project's tables."""
        types = self._types_known()
        pieces = self.reading.reads.pieces_of(self.original) or self.effect.pieces()
        written = converting.read_as_one(pieces)
        partitions = converting.insert_partitions(written)
        return {name: kind for name, kind in converting.types_by_place(written, types)
                if name not in partitions}

    def _types_known(self) -> dict[str, dict[str, str]]:
        """The columns of each of the Project's tables and their types, by its name and by its
        original's."""
        types = {name: dict(columns_given_by(table).columns)
                 for name, table in self.reading.tables.items()}
        for original, dev in self.reading.names.items():
            types.setdefault(original, types.get(dev, {}))
        return types

    def _numbers_typed(self) -> dict[str, tuple[str, ...]]:
        """The numbers typed with a point that each column of the rows the script writes is
        given, as in 1.5 AS fee; none for one a SELECT gives anything else."""
        typed = {}
        for name, items in self._items_given().items():
            typed[name] = ()
            if all(map(converting.is_typed_decimal, items)):
                typed[name] = tuple([item.this for item in items])
        return typed

    def _columns_from_a_typed_decimal(self) -> set[str]:
        """The columns of the rows the script writes that a number typed with a point is part
        of, as in amount * 0.015, itself or through a query of a WITH or in its FROM."""
        inner: set[str] = set()
        for piece in self.effect.pieces():
            if piece.tree is not None:
                inner |= _names_worked_out_from_a_typed_decimal(piece.tree)
        found = set()
        for name, items in self._items_given().items():
            if any(_holds_a_typed_decimal(item, inner) for item in items):
                found.add(name)
        return found

    def _items_given(self) -> dict[str, list[exp.Expression]]:
        """What each SELECT of the rows the script writes gives a column, by the column's name;
        none at all where one gives a `*`."""
        given: dict[str, list[exp.Expression]] = {}
        for piece in self.effect.pieces():
            if piece.tree is None:
                continue
            selects = converting.selects_stacked(converting.query_of(piece))
            names = converting.names_given_by(selects[0]) if selects else []
            for select in selects:
                items = select.expressions
                if len(items) != len(names):
                    return {}  # A SELECT * gives more columns than it has items.
                for name, item in zip(names, items, strict=True):
                    given.setdefault(name.lower(), []).append(item.unalias())
        return given

    def _note_type_not_told(self, name: str, kind: str, *, is_described: bool) -> None:
        """Keep that a column of whole numbers may be given a fraction: DESCRIBE of the original
        says, where there is one and it hasn't been asked."""
        if not is_described and self.effect.pieces()[0].kind != converting.QUERY:
            self.are_columns_untold = True
            return
        self.not_told.append(f"{name} is {with_article(kind)} in the file, and nothing says "
                             "whether your script gives it fractions, which that would cut")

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
        """A SET value the file spells otherwise than its script, or gives to a query, a folded
        staging table's too, that has another there."""
        found = []
        pieces = self.effect.pieces()
        first_values = self.reading.effects.values_set_before(pieces[0])
        for name, value in first_values.items():
            sent = self.today.values_set().get(name, "")
            if sent and sent != value and "".join(sent.split()) == "".join(value.split()):
                found.append(f"it sets {name.removeprefix('hiveconf:')} to {sent}, where your "
                             f"script sets {value}")
        still_read = set(hive_variables_in(self.today.hive))
        for piece in pieces[1:]:
            found += self._other_value_lines(piece, first_values, still_read)
        for piece in pieces:
            for each in piece.folded:
                found += self._other_value_lines(each, first_values,
                                                 _variables_left_in(self.file, piece.tree))
        return found

    def _other_value_lines(self, write: BatchStatement, first_values: dict[str, str],
                           variables_read: set[str]) -> list[str]:
        """A line for each variable a write of the script reads, of `variables_read`, those the
        file reads, that the script gives another value there than the file does: the one of
        `first_values`, those set before the table's first write."""
        found = []
        values = self.reading.effects.values_set_before(write)
        for name in hive_variables_in(write.text):
            if name in variables_read and values.get(name) != first_values.get(name):
                here = "no value"
                if name in first_values:
                    here = f"the value {first_values[name]} everywhere"
                found.append(
                    f"it gives {name.removeprefix('hiveconf:')} {here}, where your script "
                    f"gives the write at {write.where()} the value {values.get(name)}")
        return found

    def _values_set_twice(self) -> list[str]:
        """A variable whose SET line reads one your script sets again after it: the file has one
        value for each, the last, so this one follows it."""
        first = self.effect.pieces()[0]
        lines = [line for _, line in converting.split_statements(
            self.reading.effects.settings_before(first))]
        in_script = dict(filter(None, map(converting.variable_set, lines)))
        in_file = dict(filter(None, map(converting.variable_set, self.today.settings)))
        values = self.reading.effects.values_set_before(first)
        followed = saved_tables.variables_set_by(
            [f"SET {name}={value}" for name, value in in_script.items()])
        sent = self.today.values_set()
        return [f"it gives {name.removeprefix('hiveconf:')} the value {sent[name]}, where your "
                f"script gives it {values[name]}, and only then sets again what it reads"
                for name in hive_variables_in(self.today.hive)
                if name in in_file and in_file[name] == in_script.get(name)
                and values[name] not in (followed[name], sent[name])]

    def notes(self) -> list[str]:
        """What the file does otherwise than its script that is no fault to make it again for,
        as `convert` does the same today, and says so: each as a sentence, with what to do."""
        table = self.reading.tables[self.name]
        sums, notes = [], []
        for piece in self.effect.pieces():
            sums += converting.sums_written_as_counts(piece.tree)
        if (sums and not self.today.kept_whole and self.file.find(exp.Count) is not None
                and not converting.sums_written_as_counts(self.file)):
            is_a = singular_or_plural(len(sums), "is a count", "are counts")
            notes.append(f"{in_words(sums)} {is_a} of rows here, which gives 0 where the SUM "
                         "gives NULL, for a group where its condition keeps no row. To have "
                         "NULL there, write sum_of(first_match([(condition, 1)])) in place of "
                         "count_rows(where=condition)")
        if self.file.args.get("overwrite") and table._partitioned_by:
            kinds = {name: table._columns[name] or "" for name in table._partitioned_by}
            lines = self.reading.effects.lines_of_no_rows(self.original, self.name, kinds)
            notes += [line.removeprefix(f"{self.name}: ") for line in lines]
        return notes


# --- The types of its columns ----------------------------------------------------------------


def _own_columns(table: Description) -> dict[str, str]:
    """A table's columns and their types, its partition columns left out."""
    partitions = [name.lower() for name in table.partitioned_by]
    return {name.lower(): kind for name, kind in table.columns.items()
            if name.lower() not in partitions}


def _names_beside(given: dict[str, str], others: dict[str, str]) -> list[str]:
    """The name each column of a file, `given`, has in `others`: its own, or, where they have
    as many columns by other names, the one at its place, as Hive fills a table."""
    if set(given) != set(others) and len(given) == len(others):
        return list(others)
    return list(given)


def _holds_numbers(kind: str, numbers: tuple[str, ...]) -> bool:
    """Whether a column of type `kind` holds each number typed with a point, digit for digit."""
    if _word_of(kind) == "double":
        return all(Decimal(repr(float(number))) == Decimal(number) for number in numbers)
    if _word_of(kind) != "decimal":
        return False
    digits, places = map(int, re.findall(r"\d+", type_with_its_sizes(kind)))
    values = [Decimal(number) for number in numbers]
    return all(value == round(value, places) and value < 10 ** (digits - places)
               for value in values)


def _fraction_digits(decimal: str) -> int:
    return int(re.findall(r"\d+", type_with_its_sizes(decimal))[1])


def _holds(kind: str, value: str) -> bool:
    """Whether a column of type `kind` holds each value of type `value` as it is."""
    return (is_type_change_allowed(value, kind)
            or hive_type_name(value) == "date" and hive_type_name(kind) == "timestamp")


def _saves_other_values(kind: str, original: str, saved: str, *, rows_matched: bool) -> bool:
    """Whether a column of type `kind` may hold another value than one of type `original`,
    given a value of type `saved`, "" for one untold: it cuts one the original keeps, or keeps
    one the original rounds, which `rows_matched` says no row showed."""
    if not is_ordered(kind) or not is_ordered(original):
        return False  # An array, a map or a struct, which Hive cuts into no other.
    if not (saved and _holds(kind, saved)):
        return not _holds(kind, original)
    if rows_matched or hive_type_name(kind) == hive_type_name(original):
        return False
    # A fraction in a decimal or a whole number, which the original rounds to its digits.
    is_a_fraction = _word_of(saved) in NUMBER_RANKS[4:]
    rounds = _word_of(original) in NUMBER_RANKS[:5]
    return is_a_fraction and rounds and not _holds(original, saved)


class _ColumnTypes(NamedTuple):
    """A column's type in a table's file, `here`; in its original, `there`; and of what the
    script saves in it, `saved`, each "" where nothing tells it. `typed` has the numbers typed
    with a point it is given alone, and `is_from_typed` says that one is part of what it is
    worked out from: an older Conversion took one, and that, for a double, and Hive has a
    decimal there."""

    here: str
    there: str
    saved: str
    typed: tuple[str, ...]
    is_from_typed: bool

    def is_taken_for_a_double(self) -> bool:
        return (self.is_from_typed and _word_of(self.here) in FLOATS
                and _word_of(self.saved) not in FLOATS)

    def is_less_exact(self) -> bool:
        """Whether the file has a double for the original's decimal: it holds 0.015 to the
        digit, and what multiplies by it still rounds otherwise."""
        return self.is_taken_for_a_double() and _word_of(self.there) == "decimal"

    def hold_what_is_typed(self) -> bool:
        return bool(self.typed) and _holds_numbers(self.here, self.typed)

    def are_right(self) -> bool:
        """Whether each row holds the number typed, in the file's table and in the original."""
        if not self.hold_what_is_typed():
            return False
        if not self.there:
            return not self.is_taken_for_a_double()
        return _holds_numbers(self.there, self.typed) and not self.is_less_exact()

    def is_a_guess(self) -> bool:
        """Whether the older Conversion guessed the file's type, which only the original
        settles."""
        return bool(self.typed) or self.is_taken_for_a_double()

    def is_open(self) -> bool:
        """Whether the script alone can't say that the file's type is wrong, where a number
        typed with a point is part of the value: only the original tells how many whole digits
        Hive gave it. A fraction the file has too few digits for is cut whatever that is."""
        if not self.is_from_typed:
            return False
        return (not self.saved or _word_of(self.here) in FLOATS
                or _word_of(self.here) == _word_of(self.saved) == "decimal"
                and _fraction_digits(self.here) >= _fraction_digits(self.saved))

    def differ(self, *, rows_matched: bool) -> bool:
        """Whether the two tables may hold other values, where the original's type is told."""
        if not self.there:
            return False
        return (self.hold_what_is_typed() or self.is_less_exact() or _saves_other_values(
            self.here, self.there, self.saved, rows_matched=rows_matched))

    def are_told(self) -> bool:
        """Whether what the column holds is known to fit the file's type, or was held beside the
        original's."""
        return bool(self.there) or (bool(self.saved) and _holds(self.here, self.saved)
                                    and not self.is_taken_for_a_double())

    def is_whole(self) -> bool:
        return hive_type_name(self.here) in WHOLE_NUMBERS


def _names_worked_out_from_a_typed_decimal(query: exp.Expression) -> set[str]:
    """The columns, by their names, that a query or one in it works out from a number typed
    with a point, itself or from another of these."""
    found: set[str] = set()
    aliases = list(query.find_all(exp.Alias))
    is_growing = True
    while is_growing:
        more = {each.alias.lower() for each in aliases
                if _holds_a_typed_decimal(each.this, found)}
        is_growing = not more <= found
        found |= more
    return found


def _holds_a_typed_decimal(value: exp.Expression, names: set[str]) -> bool:
    """Whether a value holds a number typed with a point, or a column of one of `names`."""
    return (any(map(converting.is_typed_decimal, value.find_all(exp.Literal)))
            or any(each.name.lower() in names for each in value.find_all(exp.Column)))


def _word_of(kind: str) -> str:
    """A type's name without its sizes."""
    return hive_type_name(kind).partition("(")[0]


# --- The lines -------------------------------------------------------------------------------


def _is_settled(path: Path, name: str) -> bool:
    """Whether a table's file was made by this convert, or holds the line that says it is right
    as it is."""
    return _is_made_now(path, name) or is_right_as_it_is(path)


def _is_made_now(path: Path, name: str) -> bool:
    """Whether a table's file was made by this convert."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except SyntaxError:
        return False
    return (ast.get_docstring(tree) or "").startswith(f"{name}, converted from ")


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
    table whose columns' order it waits for, which one line says of them all; or `gone`, its
    scripts that were moved away, which one line says of all their tables. `is_a_note` is of
    a table that does what its script does, but for what `convert` says of one today too.
    `read_instead` is what to read in place of a table convert makes no more, whose line ends
    with how to remove it."""

    line: str
    original: str = ""
    is_a_note: bool = False
    gone: tuple[_Gone, ...] = ()
    read_instead: str = ""


class ToSettle(NamedTuple):
    """What waits for you among the tables an older convert made: a line for each, but one for
    all that wait for their columns' order, and one for all whose script or folder of scripts
    was moved away; and how many tables that is."""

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
    reads that table again. It also asks for the columns of each converted table itself, and
    says where they aren't its file's."""
    said = _read_beside_their_scripts(root, tables)
    stopped: dict[str, str] = {}
    waiting = sorted({each.original for each in said.values() if each.original})
    if waiting and query is not None:
        stopped = _ask_for_columns(root, waiting, query)
        said = _read_beside_their_scripts(root, tables)
    lines = [f"{each.line} {_how_to_remove(root, name, each.read_instead)}"
             if each.read_instead else each.line for name, each in said.items() if each.line]
    lines += _lines_of_scripts_gone({name: each.gone for name, each in said.items()
                                     if each.gone})
    waiting_files = {project.table_file_path(name): each.original
                     for name, each in said.items() if each.original}
    if waiting_files:
        lines.append(_line_of_those_waiting(waiting_files, stopped))
    count = sum(any(each) for each in said.values())
    right = {name for name, each in said.items() if each.is_a_note or not any(each)}
    in_warehouse = _columns_in_the_warehouse(root, tables, right, query)
    columns_of = columns_of_originals(query)
    rows = lines_of_rows_from_before(root, tables, in_warehouse, columns_of)
    named = {line.partition(" ")[0] for line in rows}
    others = _lines_of_other_columns(root, tables, {
        name: held for name, held in in_warehouse.items()
        if held is not None and project.table_file_path(name) not in named}, columns_of)
    return ToSettle([*lines, *rows, *others], count + len(rows) + len(others))


def _columns_in_the_warehouse(root: Path, tables: list[Table], right: set[str],
                              query: Callable[[str], pd.DataFrame] | None
                              ) -> dict[str, Description | None]:
    """The columns DESCRIBE gives of each converted table whose file does what its script does,
    None for one that isn't in the warehouse: those of `right`, and each this convert made, but
    for one you have settled. Nothing with no `query`."""
    found: dict[str, Description | None] = {}
    for table in tables if query is not None else []:
        path = root / project.table_file_path(table._name)
        if (not isinstance(table, saved_tables.SavedTable) or is_right_as_it_is(path)
                or not (table._name in right or _is_made_now(path, table._name))):
            continue
        try:
            found[table._name] = describe_table(table._name, query, "project.check(query)")
        # Your query can raise any type. project.check() names an error but this one, as it
        # asks for each Saved table's file format too.
        except Exception as error:  # noqa: BLE001
            if project.NO_SUCH_TABLE.search(str(error)):
                found[table._name] = None
    return found


def _lines_of_other_columns(root: Path, tables: list[Table],
                            in_warehouse: dict[str, Description],
                            columns_of: Callable[[str], Description | None]) -> list[str]:
    """A line for each table of `in_warehouse`, as DESCRIBE gives it, whose file gives other
    columns, with what to run. `columns_of` gives the columns of an original."""
    by_name = {table._name: table for table in tables}
    converted = _tables_converted(root, by_name) if in_warehouse else {}
    lines = []
    for name, held in in_warehouse.items():
        what_to_do = line_of_other_columns(
            by_name[name], held, _original_of(converted.get(name)) or "",
            " If the warehouse has the right columns, correct that file instead. If both are "
            f"right as they are, add the line {SETTLED_BY} = True to it.", columns_of)
        if what_to_do:
            lines.append(f"{project.table_file_path(name)}: {what_to_do}")
    return lines


def _original_of(made: _Converted | None) -> str | None:
    """The table the script of a converted table writes; None for a query alone, or where no
    one batch is known to have made it."""
    if made is None or made.batch is None:
        return None
    return made.batch.originals().get(made.made_as)


def rows_from_before(root: Path, tables: list[Table], names: Iterable[str]
                     ) -> dict[str, FromBefore]:
    """Each table of `names`, which convert is about to make again, that a check names, and each
    prod copy of one, by the table's name, with what the log is to hold of it."""
    said = _read_beside_their_scripts(root, tables)
    by_name = {table._name: table for table in tables}
    converted = _tables_converted(root, by_name)
    found = {}
    for name in names:
        if name not in said or said[name].is_a_note or not any(said[name]):
            continue
        original = _original_of(converted.get(name))
        found[name] = FromBefore(original, "", columns_given_by(by_name[name]))
        for prod, copy in converted.items():
            if prod != name and copy.made_as == name and prod in said and any(said[prod]):
                found[prod] = FromBefore(original, name, columns_given_by(by_name[prod]))
    return found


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


def _lines_of_scripts_gone(tables: dict[str, tuple[_Gone, ...]]) -> list[str]:
    """A line for the tables of each script that was moved away, or of each folder of scripts
    that was, `tables` each with its scripts: where to put them back."""
    alike: dict[tuple[str, ...], list[str]] = {}
    for name, gone in tables.items():
        where = tuple(dict.fromkeys(each.folder or each.path for each in gone))
        alike.setdefault(where, []).append(name)
    lines = []
    for names in alike.values():
        gone: list[_Gone] = []
        for name in names:
            gone += [each for each in tables[name] if each not in gone]
        lines.append(_line_of_scripts_gone(list(map(project.table_file_path, names)), gone))
    return lines


def _line_of_scripts_gone(files: list[str], gone: list[_Gone]) -> str:
    """One such line, of the tables' `files` and their scripts."""
    weren_t = singular_or_plural(len(files), "wasn't", "weren't")
    them = singular_or_plural(len(files), "it", "them")
    is_right = singular_or_plural(len(files), "the table is", "the tables are")
    tail = (f"If you have {singular_or_plural(len(gone), 'it', 'them')} no more and {is_right} "
            f"right, add the line {SETTLED_BY} = True to "
            f"{singular_or_plural(len(files), 'that file', 'each file')}.")
    if len(gone) == 1:
        [script] = gone
        its = singular_or_plural(len(files), "its", "their")
        return (f"{in_words(files)} {weren_t} checked against the script an older Toolbox "
                f"converted {them} from: {its} script, {script.path}, isn't where "
                f"{script.listed_in} says. Put the script back there, or a copy of it in "
                f"{script.copy_into}, then run project.check() again: it checks {them} then. "
                f"{tail}")
    copies = "; ".join(f"{Path(each.path).name} in {each.copy_into}" for each in gone)
    missing = f"the scripts {in_words([each.path for each in gone])} aren't"
    folders = {each.folder for each in gone}
    if len(folders) == 1 and "" not in folders:
        missing = f"the folder their scripts were in, {folders.pop()}, isn't"
    return (f"{in_words(files)} {weren_t} checked against the scripts an older Toolbox "
            f"converted {them} from: {missing} there any more. To have {them} checked, put the "
            f"scripts back there, or put a copy of each here: {copies}. Then run "
            f"project.check() again. {tail}")


def _line_of_those_waiting(files: dict[str, str], stopped: dict[str, str]) -> str:
    """The one line of every table that waits for its original's columns, `files` each with
    the original; `stopped` says why DESCRIBE gave none, where it was asked."""
    weren_t = singular_or_plural(len(files), "wasn't", "weren't")
    them = singular_or_plural(len(files), "it", "them")
    tables = counted(len(files), "converted table")
    line = (f"{tables} {weren_t} checked against the script an older Toolbox converted "
            f"{them} from: {in_words(list(files))}. Hive fills a table's columns by "
            "position, and cuts a value to its column's type, and nothing in this Project says "
            "their order, or one of their types. ")
    if not stopped:
        return (f"{line}{_IN_THE_WORKBENCH}, run project.check(query): it asks your warehouse "
                f"for them with DESCRIBE, and checks {them} for you.")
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
        return _line_of_faults(name, relative, made, today)
    except _ColumnsNotTold as waits:
        return _Said("", waits.original)
    except _ScriptsGone as moved:
        return _Said("", gone=moved.gone)
    # Whatever stops one table's reading, the Upgrade and the other tables go on.
    except Exception as error:  # noqa: BLE001
        why = error
        if not isinstance(error, _NotRead):
            why = _NotRead(f"reading the two stopped with {type(error).__name__}: "
                           f"{one_line_message(error).rstrip('.')}")
    line = (f"{relative} wasn't checked against the script an older Toolbox converted "
            f"it from: {why}. {_KEEP}")
    if isinstance(why, _MadeUnderAnother):
        table = f"project.table({python_literal(why.instead)})"
        return _Said(f"{line} {why.make_again}\n{_IN_THE_WORKBENCH}, create and write "
                     f"{why.instead}: {table}.create(execute), then {table}.write(execute). "
                     f"Keep {relative} until then.", read_instead=why.instead)
    if why.make_again:
        line = (f"{line} {why.make_again}\n{_ROWS_STAY}, and project.check() then says what to "
                "run.")
    return _Said(line)


# How a table that is right is settled, and one that isn't is made again. What to run for its
# rows is said once its file is made again, as that may give the table other columns.
_KEEP = f"If the table is right, add the line {SETTLED_BY} = True to that file."
_ROWS_STAY = ("That mends its code alone. The rows already saved stay as they are until they "
              "are written again")
_IN_THE_WORKBENCH = "In admin/workbench.ipynb, once its connect(...) is filled in"


def _line_of_faults(name: str, relative: str, made: _Converted, today: LogicToday) -> _Said:
    """What one table's file does that its script doesn't, and the call to run, or what else to
    know of it; no line for nothing."""
    reading = made.batch.reading()
    make_again = reading.scripts.make_again()
    by_name = {dev: original for original, dev in reading.names.items()}
    original = by_name.get(made.made_as)
    if original is None:
        raise _why_not_written(made, reading, make_again)
    file = converting.one_insert(today.hive)
    if today.why_not or file is None:
        raise _NotRead(today.why_not or "its write() isn't one INSERT", make_again)
    hive_made = made.batch.hive_kept(made.made_as)
    rows_matched = _matched_its_original(made.batch.compare_kept(made.made_as))
    try:
        compared = _Compared(name, original, reading, converting.one_insert(hive_made), today,
                             file, made.made_as, rows_matched=rows_matched)
        faults = compared.faults()
    except converting.ConversionRefused as refusal:
        raise _NotRead(f"convert now stops at its script. {_what_and_why(refusal)}",
                       reading.scripts.change_and_make_again(refusal)) from refusal
    if not faults and (compared.are_columns_untold
                       or not compared.is_order_told and not rows_matched):
        raise _ColumnsNotTold(original)
    if not faults and compared.not_told:
        raise _NotRead(compared.not_told[0], make_again)
    if not faults:
        notes = compared.notes()
        if not notes:
            return _Said("")
        said = ". ".join(f"{each[:1].upper()}{each[1:]}" for each in notes)
        return _Said(f"{relative} does what its script does, but for what follows. Once that "
                     "is settled, or if it makes no difference to you, add the line "
                     f"{SETTLED_BY} = True to that file. {said}", is_a_note=True)
    line = (f"{relative} doesn't do what the script an older Toolbox converted it from does: "
            f"{'. Also, '.join(faults)}. {compared.swapped_in_a_table()}{_KEEP}")
    if name != made.made_as:
        return _Said(f"{line} It is the prod copy of {made.made_as}, so once that one is "
                     f"right, run project.table({python_literal(made.made_as)}).promote() in "
                     f"admin/workbench.ipynb. {_ROWS_STAY}, and project.check() then says what "
                     "to run.")
    if not any(each.kind in converting.MAKES and each.table == original
               for each in reading.reads.ordered):
        return _Said(f"{line} The call below makes no {name} any more, as the tables that "
                     f"read it hold its rows in their own query. {make_again}\nWait until "
                     "those tables are made again and written.", read_instead="another table")
    return _Said(f"{line} {make_again}\n{_ROWS_STAY}, and that call prints what to run for "
                 "them.")


def _matched_its_original(compare: str) -> bool:
    """Whether a table's compare.md found the rows of its original in it, each column beside
    the one of its name, so no value is in another column."""
    return (_ROWS_MATCHED.search(compare) is not None
            and "The Statement and the original give different rows" not in compare)


def _how_to_remove(root: Path, name: str, read_in_its_place: str) -> str:
    """The last step for a table convert makes no more, after which nothing is left without it:
    first what reads it reads `read_in_its_place`. Then remove() takes its file away, and stops
    while anything still reads it."""
    readers = [each.relative_to(root).as_posix() for each in dict.fromkeys([
        *files_importing(root, f"{project.TABLES}.{name}"), *runs_loading(root, name)])]
    first = "Run"
    if readers:
        first = f"In {in_words(readers)}, read {read_in_its_place} in place of {name}. Then run"
    return (f"{first} project.table({python_literal(name)}).remove(), which moves its file to "
            "admin/removed/, or stops and names what still reads it.")


class _MadeUnderAnother(_NotRead):
    """That convert makes a table as `instead` now, which its script renames it to."""

    def __init__(self, why: str, make_again: str, instead: str) -> None:
        super().__init__(why, make_again)
        self.instead = instead


def _why_not_written(made: _Converted, reading: _Reading, make_again: str) -> _NotRead:
    """Why the script no longer makes a table: most often, it builds it under a temporary
    name, which convert now passes over."""
    original = made.batch.originals()[made.made_as]
    for each in reading.effects.ordered:
        if each.note == converting.RENAMED and each.table == original:
            renamed = converting.full_table_name(each.tree.find(exp.AlterRename).this,
                                                 reading.scripts.database)
            last = reading.names.get(renamed, renamed)
            return _MadeUnderAnother(
                f"at {each.where()}, its script renames {original} to {renamed}, so convert "
                f"now makes {last} in its place", make_again, last)
    return _NotRead(f"its script writes no {made.made_as}", make_again)
