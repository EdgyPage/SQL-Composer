"""Conversions: Hive someone else wrote, read and written again as the Toolbox's own Python.

convert_query(text, columns_of) reads one Hive query with sqlglot and gives back a
ConvertedQuery: the Python that builds the same query from Clause functions, as a Table
notebook's logic holds it, and what it found on the way, each with its line in the Hive. What
no Toolbox function writes yet is kept as Hive at the smallest size it can be (ADR 0014): one
function the Toolbox doesn't wrap becomes hive_function(...); one expression no function
writes, an Unchecked expression;
one CTE no Statement can be, an Unchecked derived table; a query the Toolbox can't read at
all, an Unchecked statement. A long IN list and a lookup CASE become named constants.

The Python is the Conversion: run, it gives the Statement, and its Hive is compared with the
original's. Which opt-outs the Statement needs is found by running it, since only the Guards
know: with_opt_out adds the one a Guard's or Load limit's refusal names to the call it names.
"""

from __future__ import annotations

import ast
import contextlib
import io
import keyword
import logging
import re
import tokenize
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import NoReturn

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

from ..core.describe import Description
from ..core.engine import sort_array_class
from ..core.script_tags import (
    TAG,
    misshapen_tag_line,
    readable_tags,
    tag_name,
    tag_pieces,
    tags_as_written,
    tags_in,
)
from ..core.shared import (
    counted,
    escaped_literal,
    in_words,
    python_literal,
    singular_or_plural,
    split_table_name,
    unchecked_expression_text,
)
from ..core.writing import (
    name_in_hive, read_hive, replace_text_in_arithmetic, sql_text, typed_hive,
)
from ..decision_types import TableKind, TableWrite

# An IN list with at least this many values becomes a named constant.
LONG_LIST = 4

# The Toolbox's condition functions, by the sqlglot comparison they write, and the one that
# says the same with its two sides swapped.
_COMPARISONS = {
    exp.EQ: ("equals", "equals"),
    exp.NEQ: ("not_equals", "not_equals"),
    exp.GT: ("more_than", "less_than"),
    exp.GTE: ("at_least", "at_most"),
    exp.LT: ("less_than", "more_than"),
    exp.LTE: ("at_most", "at_least"),
}
# Each comparison's opposite, which NOT of it is.
_OPPOSITES: dict[type[exp.Expression], type[exp.Expression]] = {
    exp.EQ: exp.NEQ,
    exp.NEQ: exp.EQ,
    exp.GT: exp.LTE,
    exp.GTE: exp.LT,
    exp.LT: exp.GTE,
    exp.LTE: exp.GT,
}
# Its aggregates, by the sqlglot aggregate they write.
_AGGREGATES = {exp.Sum: "sum_of", exp.Avg: "average_of", exp.Min: "min_of", exp.Max: "max_of"}
# The arithmetic Python writes for the Toolbox, by the sqlglot operator it writes.
_BINARY = {exp.Add: "+", exp.Sub: "-", exp.Mul: "*", exp.Div: "/"}
# Names the generated Python imports or defines, which a table's alias mustn't take.
SAVED_FUNCTIONS = {"create", "preview", "write", "rows", "converted", "session_settings"}
_TAKEN = {"ops", "mart", "query", "execute", "statement", "derived", "converted"}


class Unconvertible(Exception):
    """A piece of the Hive no Toolbox function writes yet; the message says what. It never
    reaches the user: a Conversion catches it and writes the piece as an Unchecked one, with a
    finding, so it isn't a refusal and needs no four parts."""


class ConversionRefused(Exception):
    """Hive a Conversion can't take: one query it can't read, such as an INSERT ...
    VALUES, or a batch it can't order or name, such as two tables in different scripts that
    read each other. Its text is why; `what` and `fix` are the rest of convert's refusal, and
    `line` is the line of the statement's own text it is about, where one is known."""

    def __init__(self, why: str, *, line: int | None = None,
                 what: str = "couldn't read the Hive as a table's query or write",
                 fix: str = "Check that statement in a copy of the script, then convert the "
                 "copy") -> None:
        super().__init__(why)
        self.line = line
        self.what = what
        self.fix = fix


@dataclass
class Finding:
    """What a Conversion found at one line of the Hive.

    Its kind is "unchecked", "constant", "settings", "dropped", "changed", "kept", "variable",
    "tag" or "table"; "kept" is Hive kept as written that the user's Hive may refuse, such as
    SORT_ARRAY's second argument."""

    line: int | None
    kind: str
    text: str
    # Whether the Python may give other rows than the Hive it is made from.
    rows_may_differ: bool = False

    def __str__(self) -> str:
        return f"line {self.line}: {self.text}" if self.line else self.text


@dataclass
class ConvertedQuery:
    """A query read from Hive, as the Python that builds it again."""

    tables: list[str] = field(default_factory=list)  # each table it reads, as "db.table"
    missing: list[str] = field(default_factory=list)  # those with no Table reference
    settings: dict[str, str] = field(default_factory=dict)  # its SET lines
    # The write its INSERT made: "INSERT_OVERWRITE" or "INSERT_INTO", None for a query alone;
    # the table it wrote; every column of its PARTITION(...), in order, and those it gave a
    # value, by name, as Python; and the columns it listed after the table's name.
    write: str | None = None
    written_table: str | None = None
    partition_columns: list[str] = field(default_factory=list)
    static_partition: dict[str, str] = field(default_factory=dict)
    insert_columns: list[str] = field(default_factory=list)
    constants: list[tuple[str, str]] = field(default_factory=list)  # (name, Python value)
    assignments: list[tuple[str, str]] = field(default_factory=list)  # (name, Python), in order
    query: str = ""  # the Python of the Statement itself
    # The Python of each of its clauses, when it is one SELECT: rows() gives them, so the
    # Saved table's write() can put its INSERT before them.
    clauses: list[str] | None = None
    names: set[str] = field(default_factory=set)  # the Toolbox names it uses
    # In a table's file, the import of each source from its own file.
    table_imports: list[str] = field(default_factory=list)
    source_aliases: set[str] = field(default_factory=set)
    findings: list[Finding] = field(default_factory=list)
    kept_whole: bool = False  # the whole query stayed an Unchecked statement
    kept_because: str = ""  # why it did, for its REVIEWED line
    # Each Script tag it holds, by its NAME: True when it sits inside quotes, part of a string.
    tag_is_quoted: dict[str, bool] = field(default_factory=dict)
    # In a table file, each proposed name has a Decision. The query's own outputs use
    # the same Python expressions as their names in the SavedTable call.
    name_decisions: list[NamedColumn] = field(default_factory=list)
    output_names: dict[str, str] = field(default_factory=dict)
    renamed: dict[str, str] = field(default_factory=dict)
    output_order: list[str] = field(default_factory=list)

    def note_tag(self, name: str, quoted: bool) -> None:
        """One Script tag needs the same kind of answer everywhere in this table."""
        if self.tag_is_quoted.get(name, quoted) != quoted:
            raise ConversionRefused(
                f'<PARM="{name}"/> stands both bare and inside quotes in one table\'s '
                "Hive, and one value can't be written both with its quotes and without "
                "them: in your copy of the script, write the value in place of the quoted "
                "one, then convert again")
        self.tag_is_quoted[name] = quoted

    def _bindings(self) -> tuple[list[str], list[str]]:
        """Assignments before the query. A CTE or constant can itself read a Run value,
        so with Script tags build them inside rows() or converted()."""
        before, inside = [], []
        for pairs in (self.constants, self.assignments):
            for name, value in pairs:
                line = f"{name} = {value}"
                local = name != "HIVE_SETTINGS" and name not in self.source_aliases
                if self.tag_is_quoted and local:
                    inside.append("    " + _indented(line, 4))
                else:
                    before.append(line)
            if before and before[-1]:
                before.append("")
        return before, inside

    def logic(self) -> str:
        """The Python of the whole Conversion, as its table's file holds it: its imports, its
        constants, each table and CTE it reads, and converted(), which gives the Statement;
        when it is one SELECT, rows() too, its clauses, which converted() reads. A Script tag
        stands in it as written: saved_table_logic makes each place read TAGS."""
        lines = []
        query_type = "UncheckedStatement" if self.kept_whole else "Statement"
        names = sorted(self.names | {query_type}
                       | ({"Clause"} if self.clauses is not None else set())
                       | ({"SessionSettings", "hive_settings"} if self.settings else set()))
        lines.append("from sqlglot_composer import (\n"
                     + "".join(f"    {name},\n" for name in names) + ")")
        lines += self.table_imports
        lines.append("")
        before, inside = self._bindings()
        lines += before
        if self.settings:
            lines += _session_settings_lines(self.settings)
        if self.clauses is not None:
            lines += ["", "def rows() -> list[Clause]:",
                      '    """The clauses of the query, which converted() and a write '
                      'share."""',
                      *inside,
                      "    return [\n" + "".join(f"        {_indented(clause, 8)},\n"
                                             for clause in self.clauses) + "    ]",
                      "", "", "def converted() -> Statement:",
                      '    """The query, as the Hive this Conversion was made from writes '
                      'it."""',
                      "    return statement(*rows())"]
        else:
            lines += ["", f"def converted() -> {query_type}:",
                      '    """The query, as the Hive this Conversion was made from writes '
                      'it."""',
                      *inside,
                      f"    return {_indented(self.query, 4)}"]
        return "\n".join(lines) + "\n"


def _settings_dict(settings: dict[str, str]) -> str:
    """The converted Session settings, as Python."""
    return '{"converted": {\n' + "".join(
        f"    {python_literal(name)}: {python_literal(value)},\n"
        for name, value in settings.items()) + "}}"


def _session_settings_lines(settings: dict[str, str]) -> list[str]:
    """session_settings(), which gives the SET lines sent before the table's writes."""
    return ["", "def session_settings() -> SessionSettings:",
            '    """A Scheduled run sends these SET lines before this table\'s first write. '
            'Calling\n    the Saved table\'s write(execute) sends them too."""',
            "    HIVE_SETTINGS = " + _indented(_settings_dict(settings), 4),
            '    return hive_settings("converted", sets=HIVE_SETTINGS)', ""]


def _with_tags_read(source: str, tag_is_quoted: dict[str, bool]) -> str:
    """Python source with each string that holds a Script tag made to read TAGS in the tag's
    place: '<PARM="X"/>' becomes tag_text(TAGS["X"]), and 'a <PARM="X"/> b' becomes
    "a " + tag_text(TAGS["X"]) + " b", tag_text calling a Run value's function each time.
    A tag that stood bare, as `tag_is_quoted` says, in Hive kept whole, becomes
    tag_text(TAGS["X"], quoted=False), Hive, its value's own quotes and all. A tag in
    backticks, as a bare one is read, is read so too, its backticks dropped, as the answer is
    written where the tag stood."""
    starts = [0]
    for line in source.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    swaps = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.STRING:
            continue
        value = ast.literal_eval(token.string)
        if not isinstance(value, str) or not TAG.search(value):
            continue
        begin = starts[token.start[0] - 1] + token.start[1]
        end = starts[token.end[0] - 1] + token.end[1]
        swaps.append((begin, end, _tags_read(value, tag_is_quoted)))
    for begin, end, written in reversed(swaps):
        source = source[:begin] + written + source[end:]
    if swaps and TAG_TEXT_IMPORT not in source:
        lines = source.split("\n")
        at = _after_imports(lines)
        lines[at:at] = [TAG_TEXT_IMPORT]
        source = "\n".join(lines)
    return source


# The import of tag_text, for a string a Script tag stands in: each its place.
TAG_TEXT_IMPORT = "from sqlglot_composer import tag_text  # for each Script tag in a string"


def _tags_read(value: str, tag_is_quoted: dict[str, bool]) -> str:
    """A string holding Script tags, as Python that reads each tag's place from TAGS: a tag
    inside quotes as its text, and a bare one, in Hive kept whole, as Hive, its value's own
    quotes and all, as `tag_is_quoted` says of each."""
    parts = []
    for piece, name in tag_pieces(value):
        if name is not None and not tag_is_quoted.get(name, True):
            parts.append(f"tag_text(TAGS[{python_literal(name)}], quoted=False)")
        elif name is not None:
            parts.append(f"tag_text(TAGS[{python_literal(name)}])")
        else:
            parts.append(python_literal(piece))
    return " + ".join(parts)


def _write_imports(lines: list[str], returns: list[str], has_tags: bool,
                   needs_columns: bool) -> None:
    """Add what create() and write() import to the logic's own import, its first block."""
    end = lines.index(")")
    names = {line.strip().rstrip(",") for line in lines[1:end]}
    names.update([*returns, "SavedTable", "Statement", "create_table"])
    if needs_columns:
        names.add("check_columns")
    if has_tags:
        names.add("script_tag_answers")
    lines[1:end] = [f"    {name}," for name in sorted(names)]


def saved_table_logic(logic: str, saved_table: str, short: str, write: str | None,
                      static_partition: dict[str, str], whole_hive: str | None = None,
                      only_new_rows: bool = False, newest_version: str | None = None,
                      *, definition: str,
                      script_tags: dict[str, bool] | None = None,
                      needs_columns: bool = False) -> str:
    """A converted query's logic, `logic`, made its Saved table's file: `definition`, the
    table's own SavedTable(...), `short`, and Decision lines, after the imports, then create(),
    preview() and write(), as the saved_table Template has them. write() writes `saved_table`
    as the original's INSERT did, `write` (INSERT_OVERWRITE when it had none), with its static
    partition values, or, `only_new_rows`, as a New-rows write, INSERT_INTO(...,
    only_new_rows=True), as a Final query's is proposed (Toolbox 8.10, ticket 12), or, given
    `newest_version`, its Version column, as a Newest-version write, INSERT_OVERWRITE(...,
    newest_version=<short>.<column>) (Toolbox 8.11, ticket 03): through
    rows() when the logic has one, else through converted() as a Derived table; or, when the
    whole query stayed an Unchecked statement, as `whole_hive`, the INSERT's Hive, an
    Unchecked statement too."""
    lines = logic.rstrip("\n").split("\n")
    if only_new_rows:
        write = "INSERT_INTO"
    if newest_version is not None:
        write = "INSERT_OVERWRITE"
    returns, body = _write_body(logic, short, write, static_partition, whole_hive,
                                only_new_rows, newest_version)
    _write_imports(lines, returns, bool(script_tags), needs_columns)
    guard = [f"    check_columns({short})"] if needs_columns else []
    lines += [
        "",
        "",
        "def create() -> Statement:",
        f'    """Create {saved_table} from its Table reference, if it isn\'t there yet."""',
        *guard,
        f"    return create_table({short}, may_exist=True)",
        "",
        "",
        f"def preview() -> {returns[0]}:",
        '    """The rows write() would save, as a SELECT to run and check first."""',
        "    return converted()",
        "",
        "",
        f"def write() -> {returns[0]}:",
        f'    """Build the statement that saves the query\'s rows in {saved_table}."""',
        *guard,
        *body,
    ]
    # Read tags even in a write kept whole. Insert the table's own lines afterwards:
    # TAGS holds the original text of each unanswered tag.
    if script_tags:
        lines = _with_tags_read("\n".join(lines), script_tags).split("\n")
    at = _after_imports(lines)
    lines[at:at] = ["\n" + definition]
    return "\n".join(lines) + "\n"


def _write_body(logic: str, short: str, write: str | None, static_partition: dict[str, str],
                whole_hive: str | None, only_new_rows: bool,
                newest_version: str | None = None) -> tuple[list[str], list[str]]:
    """What a Saved table's write() gives and the names it needs, the type it gives first,
    and its body's lines."""
    if whole_hive is not None:
        return (["UncheckedStatement", "unchecked_hive"],
                [f"    return unchecked_hive({python_literal(whole_hive)})"])
    mode = write
    if mode is None:
        mode = "INSERT_OVERWRITE"
    given = ""
    # A bare Script tag names its Partition through script_tag, which write() imports then.
    tag_imports = []
    if any(value.startswith("script_tag(") for value in static_partition.values()):
        tag_imports = ["script_tag"]
    if static_partition:
        values = ", ".join(f"{python_literal(name)}: {value}"
                           for name, value in static_partition.items())
        given = f", partition={{{values}}}"
    if only_new_rows:
        given += ", only_new_rows=True"
    if newest_version is not None:
        given += f", newest_version={short}.{newest_version}"
    if re.search(r"^def rows\(", logic, re.MULTILINE):
        return (["Statement", mode, "statement", *tag_imports],
                [f"    return statement({mode}({short}{given}), *rows())"])
    rows = "made_rows" if short == "made" else "made"
    return (["Statement", "FROM", "SELECT", "all_columns", "derived", mode, "statement",
             *tag_imports],
            [f'    {rows} = derived("converted", converted())',
             f"    return statement({mode}({short}{given}), SELECT(all_columns({rows})), "
             f"FROM({rows}))"])


def _after_imports(lines: list[str]) -> int:
    """Where imports added to a table's logic go: after its own, which open it, so the
    logic still opens with them. That is after the last import line before the first line
    that is neither an import, nor inside one, nor a comment."""
    at, inside = 0, False
    for number, line in enumerate(lines):
        if inside or line.startswith(("from ", "import ")):
            inside = line.endswith("(") or (inside and line != ")")
            at = number + 1
        elif line.strip() and not line.startswith("#"):
            break
    return at


def _indented(text: str, by: int) -> str:
    """Every line of `text` but its first indented by `by` spaces more."""
    return text.replace("\n", "\n" + " " * by)


def _start(node: exp.Expression, text: str) -> int | None:
    """Where in `text`, the Hive, a piece starts, or None where sqlglot noted no place in it.

    sqlglot notes where each name and value is, and a CASE starts at the CASE before its
    first one."""
    starts = [part.meta["start"] for part in node.walk()
              if part.meta and isinstance(part.meta.get("start"), int)]
    if not starts:
        return None
    at = min(starts)
    if isinstance(node, exp.Case):
        before = list(re.finditer(r"\bCASE\b", text[:at], re.IGNORECASE))
        at = before[-1].start() if before else at
    return at


def _hive_line(node: exp.Expression, text: str) -> int | None:
    """The line of `text`, the Hive, that a piece starts on.

    Failing that, it is the line of the nearest piece it is part of, as for a NULL, which
    sqlglot notes no line for."""
    at = _start(node, text)
    while at is None and node.parent is not None:
        node = node.parent
        at = _start(node, text)
    return None if at is None else text.count("\n", 0, at) + 1


def python_of_literal(node: exp.Expression) -> str | None:
    """A Hive literal as a Python one, or None if it isn't a plain string or number."""
    if (isinstance(node, exp.Neg) and isinstance(node.this, exp.Literal)
            and not node.this.is_string):
        return f"-{node.this.this}"
    if isinstance(node, exp.Literal):
        if node.is_string:
            return python_literal(node.this)
        return node.this
    if isinstance(node, exp.Boolean):
        return "True" if node.this else "False"
    return None


def _is_values_alone(node: exp.Expression) -> bool:
    """Whether `node` is a plain value (python_of_literal), or a +, -, * or / of values alone,
    bracketed or not, as '1' + '2': no column and no function. True and False, which Hive does
    no arithmetic on, are values alone only by themselves."""
    if isinstance(node, exp.Paren):
        return _is_values_alone(node.this)
    if isinstance(node, tuple(_BINARY)):
        sides = (node.this, node.expression)
        return (not any(isinstance(side, exp.Boolean) for side in sides)
                and all(_is_values_alone(side) for side in sides))
    return python_of_literal(node) is not None


def _is_plain_value(node: exp.Expression) -> bool:
    """Whether `node` is a plain value: a literal, or a bare Script tag, standing for one."""
    return (python_of_literal(node) is not None
            or (isinstance(node, exp.Column) and tag_name(node.name) is not None))


# What a finding on a Script tag says after the tag.
TAG_FINDING = ("Answer it on its Decision line in the table's .py file: until then the table "
               "isn't written.")


def _tags_found(query: exp.Expression) -> list[tuple[exp.Expression, str, bool]]:
    """Each Script tag in a query sqlglot read: the node it is in, its NAME, and whether it
    sits inside quotes, part of a string, or bare, read as a name in backticks."""
    found = []
    for node in query.find_all(exp.Column):
        name = tag_name(node.name)
        if name is not None:
            found.append((node, name, False))
    for literal in query.find_all(exp.Literal):
        if literal.is_string:
            found += [(literal, match.group(1), True) for match in TAG.finditer(literal.this)]
    return found


def _is_filled_with_zero(node: exp.Expression) -> bool:
    """Whether `node` is the first value of a COALESCE(node, 0)."""
    parent = node.parent
    return (isinstance(parent, exp.Coalesce) and parent.this is node
            and len(parent.expressions) == 1
            and python_of_literal(parent.expressions[0]) == "0")


def _python_name(text: str) -> str:
    """A name made plain for Python: lower case, letters, digits and _."""
    name = re.sub(r"\W+", "_", text).strip("_").lower() or "t"
    return f"t_{name}" if name[0].isdigit() else name


def _python_list(values: list[str], indent: int = 0) -> str:
    """A Python list, one value a line when it is long."""
    flat = "[" + ", ".join(values) + "]"
    if len(flat) <= 72:
        return flat
    pad = " " * (indent + 4)
    return "[\n" + "".join(f"{pad}{value},\n" for value in values) + " " * indent + "]"


def _is_star(item: exp.Expression) -> bool:
    """True for a SELECT item that is * or t.*."""
    return isinstance(item, exp.Star) or (isinstance(item, exp.Column)
                                          and isinstance(item.this, exp.Star))


def _call_name(node: exp.Expression) -> str:
    """The name a call is written with, in capitals, such as CAST or NTILE."""
    found = re.match(r"\s*(\w+)", sql_text(node))
    return found.group(1).upper() if found else type(node).__name__.upper()


# The parts of a SELECT that the Clause functions write, by sqlglot's name for each.
_WRITTEN = {"expressions", "distinct", "from_", "joins", "where", "group", "having", "order",
            "limit", "with_"}
# The parts of a SELECT a Conversion leaves out, as they change how Hive runs the query and not
# its rows, and what each did.
_DROPPED = {
    "distribute": "it only said how Hive spreads the rows over its workers",
    "sort": "it only sorted the rows within each worker, not the result, as ORDER_BY does",
    "cluster": "it only said how Hive spreads and sorts the rows over its workers",
    "hint": "it only hinted at how Hive should run the query",
}


@dataclass
class _Source:
    """One table a query reads: the Python name it is reached by and its columns, or None when
    they aren't known."""

    variable: str
    columns: list[str] | None


class _Converter:
    """The state of one Conversion: the names taken, the tables read, what it found."""

    def __init__(self, columns_of: Callable[[str], list[str] | None], database: str,
                 text: str, saved_table: str | None = None) -> None:
        self.columns_of, self.database, self.text = columns_of, database, text
        self.result = ConvertedQuery()
        self.taken = set(_TAKEN)
        self.saved_table = saved_table
        if saved_table is not None:
            self.taken.update(SAVED_FUNCTIONS)
            self.taken.update({"run_value", "script_tag", "tag_text", "script_tag_answers"})
            self.taken.add(split_table_name(saved_table)[1])
        self.ctes: dict[str, _Source] = {}
        self.table_variables: dict[tuple[str, str], str] = {}

    # --- Names ------------------------------------------------------------------------------

    def fresh(self, wanted: str) -> str:
        """A Python name no other part of the Conversion uses, as near `wanted` as can be."""
        name = _python_name(wanted)
        if keyword.iskeyword(name) or name in dir(__builtins__):
            name += "_t"
        found, number = name, 2
        while found in self.taken:
            found, number = f"{name}_{number}", number + 1
        self.taken.add(found)
        return found

    def use(self, name: str) -> str:
        """Note that the Python uses the Toolbox's `name`, and give it back."""
        self.result.names.add(name)
        return name

    def note_finding(self, node: exp.Expression, kind: str, text: str, *,
                     rows_may_differ: bool = False) -> None:
        """Note a finding at the line of the Hive `node` starts on, once."""
        finding = Finding(_hive_line(node, self.text), kind, text, rows_may_differ)
        if finding not in self.result.findings:
            self.result.findings.append(finding)

    def constant(self, wanted: str, value: str, node: exp.Expression, what: str) -> str:
        """A named constant, such as STATUS_VALUES = [...], and a finding saying so; the same
        value a second time is the same constant."""
        for name, held in self.result.constants:
            if held == value:
                return name
        name = self.fresh(wanted).upper()
        self.taken.add(name)
        self.result.constants.append((name, value))
        self.note_finding(node, "constant", f"{what} is the constant {name}")
        return name

    # --- Tables read, before anything is converted --------------------------------------

    def note_tables_read(self, query: exp.Expression) -> None:
        """Note every table the query reads, and each with no Table reference yet.

        Each is "db.table", in the order the Hive names them, however much of it converts."""
        ctes = {cte.alias for cte in query.find_all(exp.CTE)}
        tables = [table for table in query.find_all(exp.Table)
                  if table.name and (table.db or table.name not in ctes)]
        tables.sort(key=lambda table: _start(table, self.text) or 0)
        for table in tables:
            full = f"{table.db or self.database}.{table.name}"
            if full in self.result.tables:
                continue
            self.result.tables.append(full)
            if self.columns_of(full) is None:
                self.result.missing.append(full)
                self.note_finding(table, "table", f"{full} has no Table reference yet")

    def note_variables(self) -> None:
        """Note each ${...} in the Hive, such as ${hivevar:day}, kept in it as text."""
        for found in re.finditer(r"\$\{[^}]*\}", self.text):
            finding = Finding(self.text.count("\n", 0, found.start()) + 1, "variable",
                              f"{found.group()} is kept as written, and Hive fills it in "
                              "from a SET line sent first: session_settings() holds the "
                              "original's, which the table's write() sends before the write; "
                              "with none, send one with hive_settings(...), or have your "
                              "query put the value in")
            if finding not in self.result.findings:
                self.result.findings.append(finding)

    def note_tags(self, query: exp.Expression) -> None:
        """Note each Script tag in the query, bare or inside quotes, by its NAME, with a
        finding at its line; refused when one NAME is both, as one answer can't be written
        both with its quotes and without them."""
        for node, name, quoted in _tags_found(query):
            self.result.note_tag(name, quoted)
            how = "inside quotes" if quoted else "bare"
            self.note_finding(node, "tag", f'<PARM="{name}"/>, a Script tag, {how}. '
                              f"{TAG_FINDING}")

    def leave_out_sort_arrays_true(self, tree: exp.Expression) -> None:
        """Leave out each SORT_ARRAY's TRUE, Spark's second argument, which Hive's refuses, as
        ascending is how Hive's sorts; a second argument of any other kind is kept, with a
        finding that the user's Hive may refuse it.

        From sqlglot 30.24.0, SORT_ARRAY reads as ArraySort, which also says where its NULLs
        go: that is left out too, as Hive's SORT_ARRAY takes no such argument, so the Python
        written holds only the Hive's own."""
        sorts = sort_array_class()
        for node in list(tree.find_all(sorts)):
            if sorts is exp.ArraySort:
                node.set("nulls_first", None)
            ascending = node.args.get("asc")
            if ascending is None:
                continue
            if isinstance(ascending, exp.Boolean) and ascending.this is True:
                node.set("asc", None)
                self.note_finding(node, "changed", "SORT_ARRAY sorts ascending by default; "
                                  "its TRUE is left out, as Hive's takes one argument")
            else:
                self.note_finding(node, "kept", f"SORT_ARRAY's {sql_text(ascending)} is kept "
                                  "as written, though Hive's SORT_ARRAY takes one argument and "
                                  "sorts ascending, so your Hive may refuse it: if it does, "
                                  "and ascending will do, take out its second argument")

    # --- Queries ----------------------------------------------------------------------------

    def query(self, node: exp.Expression) -> str:
        """The Python of a query: a statement(...), or a Stack of them."""
        if isinstance(node, exp.Subquery):
            return self.query(node.this)
        if isinstance(node, (exp.Union, exp.Intersect, exp.Except)):
            return self.stack(node)
        if not isinstance(node, exp.Select):
            raise Unconvertible(f"a {type(node).__name__.upper()} where a query belongs")
        return (f"{self.use('statement')}(\n"
                + "".join(f"    {_indented(clause, 4)},\n" for clause in self.clauses(node))
                + ")")

    def clauses(self, node: exp.Select) -> list[str]:
        """The Python of each clause of one SELECT, in SQL order."""
        from_ = self.from_part(node)
        scope: dict[str, _Source] = {}
        clauses = [f"{self.use('FROM')}({self.source(from_.this, scope)})"]
        clauses += [self.join(join, scope) for join in node.args.get("joins") or []]
        outputs = self.outputs(node, scope)
        selected = ("SELECT_DISTINCT" if node.args.get("distinct") else "SELECT")
        items = [item for item, _ in outputs if item]
        clauses.insert(0, f"{self.use(selected)}(\n"
                       + "".join(f"    {_indented(item, 4)},\n" for item in items) + ")"
                       if len(items) > 1 or len(items[0]) > 60 or "\n" in items[0]
                       else f"{self.use(selected)}({items[0]})")
        if node.args.get("where"):
            where = self.conditions(node.args["where"].this, scope)
            clauses.append(f"{self.use('WHERE')}({where})")
        if node.args.get("group"):
            clauses.append(self.group(node.args["group"], scope))
        if node.args.get("having"):
            clauses.append(f"{self.use('HAVING')}("
                           f"{self.conditions(node.args['having'].this, scope)})")
        if node.args.get("order"):
            clauses.append(self.order(node.args["order"], scope, outputs))
        if node.args.get("limit"):
            limit = node.args["limit"].expression
            if not isinstance(limit, exp.Literal) or not limit.is_int:
                raise Unconvertible("LIMIT needs a whole number of rows")
            clauses.append(f"{self.use('LIMIT')}({limit.this})")
        return clauses

    def from_part(self, node: exp.Select) -> exp.Expression:
        """A SELECT's FROM, once its parts no Clause function writes are refused, and those
        a Conversion leaves out noted."""
        if node.args.get("laterals"):
            raise Unconvertible("LATERAL VIEW, which no Clause function writes")
        for part, given in node.args.items():
            if given and part not in _WRITTEN and part not in _DROPPED:
                raise Unconvertible(f"its {part.upper()}, which no Clause function writes")
        from_ = node.args.get("from_")
        if from_ is None:
            raise Unconvertible("a SELECT with no FROM, which statement(...) needs")
        for part, why in _DROPPED.items():
            if node.args.get(part):
                self.note_finding(node.args[part], "dropped",
                                  f"{sql_text(node.args[part])} is dropped: {why}")
        return from_

    def stack(self, node: exp.Expression) -> str:
        """UNION ALL, UNION, INTERSECT or EXCEPT of whole queries."""
        name = {exp.Intersect: "INTERSECT", exp.Except: "EXCEPT"}.get(
            type(node), "UNION" if node.args.get("distinct") else "UNION_ALL")
        parts = self.stack_parts(node)
        return (f"{self.use(name)}(\n"
                + "".join(f"    {_indented(part, 4)},\n" for part in parts) + ")")

    def stack_parts(self, node: exp.Expression) -> list[str]:
        """The Python of each query a stack holds, a stack of the same kind inside it taken
        apart, so UNION ALL of three queries is one UNION_ALL of three."""
        if node.args.get("order") is not None or node.args.get("limit") is not None:
            raise Unconvertible("ORDER BY or LIMIT on a whole UNION, which no Stack takes")
        parts = []
        for side in (node.this, node.expression):
            same = type(side) is type(node) and side.args.get("distinct") == node.args.get(
                "distinct")
            if same:
                parts += self.stack_parts(side)
            else:
                parts.append(self.query(side))
        return parts

    def outputs(self, node: exp.Select, scope: dict[str, _Source]) -> list[tuple[str, str]]:
        """Each SELECT item's Python, with the name of the column it gives.

        A * gives one item and the names of all its columns, the Python of each after the
        first empty."""
        found = []
        for number, item in enumerate(node.expressions):
            if _is_star(item):
                found += self.star(item, scope)
                continue
            name = item.alias_or_name if isinstance(item, (exp.Alias, exp.Column)) else ""
            inner = item.this if isinstance(item, exp.Alias) else item
            if _is_values_alone(inner) or isinstance(inner, exp.Null):
                value = self.unchecked(
                    inner, scope, "unchecked_column",
                    "no Toolbox function gives a plain value as a column yet")
            else:
                value = self.column_or_unchecked(inner, scope)
            if isinstance(item, exp.Alias) or not isinstance(inner, exp.Column):
                name = name or f"_c{number}"
                alias = item.meta.get("name_decision", python_literal(name))
                value = f"{self.use('AS')}({value}, {alias})"
            found.append((value, name))
        return found

    def star(self, item: exp.Expression, scope: dict[str, _Source]) -> list[tuple[str, str]]:
        """SELECT * or t.*: every column of the tables it names, through all_columns, and a
        finding saying which columns, since the Toolbox writes each one."""
        table = item.table if isinstance(item, exp.Column) else ""
        if table and table not in scope:
            raise Unconvertible(f"{table}.*, whose table the query doesn't read")
        found = []
        for alias in [table] if table else list(scope):
            source = scope[alias]
            columns = source.columns or []
            listed = ", ".join(columns) if columns else "as its Table reference lists them"
            self.note_finding(item, "changed",
                              f"the * of {alias} becomes its columns, {listed}")
            found.append((f"*{self.use('all_columns')}({source.variable})",
                          columns[0] if columns else "*"))
            found += [("", column) for column in columns[1:]]
        return found

    # --- Tables -----------------------------------------------------------------------------

    def source(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """The Python name of a table a query reads, bound in `scope` by its alias."""
        alias = node.alias
        if isinstance(node, exp.Subquery):
            if not alias:
                raise Unconvertible("a sub-query in FROM with no name")
            variable = self.fresh(alias)
            columns = self.columns_named(node.this)
            if _rows_typed_in(node.this) is not None and columns:
                # Rows typed in, which no Statement lists: Hive alone, as a CTE of them is.
                value = self.unchecked_derived_call(alias, node.this, columns)
                self.note_finding(node, "unchecked", f"the sub-query {alias}, rows typed in, "
                                  "stays Hive, in unchecked_derived(...), which the Toolbox "
                                  f"writes at the top, as WITH {alias} AS (...): no Statement "
                                  "lists rows typed in, and its Key is the one its rows show")
            else:
                query = self.query(node.this)
                value = f"{self.use('derived')}({python_literal(alias)}, {query})"
                self.note_finding(node, "changed", f"the sub-query {alias} becomes a Derived "
                                  "table, which the Toolbox writes at the top, as WITH "
                                  f"{alias} AS (...)")
            self.result.assignments.append((variable, value))
            scope[alias] = _Source(variable, columns)
            return variable
        if not isinstance(node, exp.Table):
            raise Unconvertible(f"{type(node).__name__.upper()} in FROM")
        if node.args.get("sample"):
            raise Unconvertible("TABLESAMPLE, which no Clause function writes")
        name, database = node.name, node.db
        if not database and name in self.ctes:
            cte = self.ctes[name]
            variable = cte.variable
            if alias and alias != name:
                variable = self.fresh(alias)
                self.result.assignments.append(
                    (variable, f"{self.use('AS')}({cte.variable}, {python_literal(alias)})"))
            scope[alias or name] = _Source(variable, cte.columns)
            return variable
        database = database or self.database
        full = f"{database}.{name}"
        key = (full, alias or name)
        if key not in self.table_variables:
            variable = self.fresh(alias or name)
            self.add_table_variable(full, name, alias, variable)
            self.table_variables[key] = variable
        scope[alias or name] = _Source(self.table_variables[key], self.columns_of(full))
        return self.table_variables[key]

    def add_table_variable(self, full: str, name: str, alias: str, variable: str) -> None:
        """Bind this table once per alias, retaining the alias the query uses."""
        source = self.add_source_import(full, name, variable)
        if alias and alias != name:
            source = f"{self.use('AS')}({source}, {python_literal(alias)})"
        if variable != source:
            self.result.assignments.append((variable, source))
            self.result.source_aliases.add(variable)

    def add_source_import(self, full: str, name: str, variable: str) -> str:
        """The Table reference before any AS alias: in a table's file, by its import."""
        if self.saved_table is None:
            return full
        if full == self.saved_table:
            return name
        line = f"from tables.{full} import {name}"
        if name != variable:
            line += f" as {variable}"
        self.result.table_imports.append(line)
        return variable

    def join(self, node: exp.Join, scope: dict[str, _Source]) -> str:
        """A join as the Clause function that writes it, ON= its condition."""
        side, kind = (node.side or "").upper(), (node.kind or "").upper()
        name = {("", ""): "JOIN", ("", "INNER"): "JOIN", ("LEFT", ""): "LEFT_JOIN",
                ("LEFT", "OUTER"): "LEFT_JOIN", ("FULL", ""): "FULL_JOIN",
                ("FULL", "OUTER"): "FULL_JOIN", ("", "CROSS"): "CROSS_JOIN",
                ("LEFT", "SEMI"): "SEMI_JOIN", ("LEFT", "ANTI"): "ANTI_JOIN"}.get((side, kind))
        if name is None:
            raise Unconvertible(f"{' '.join(filter(None, [side, kind]))} JOIN, which no Clause "
                                "function writes")
        variable = self.source(node.this, scope)
        if name == "CROSS_JOIN" or not node.args.get("on"):
            if node.args.get("using"):
                raise Unconvertible("JOIN ... USING, which no Clause function writes")
            return f"{self.use(name)}({variable})"
        return f"{self.use(name)}({variable}, ON={self.conditions(node.args['on'], scope)})"

    def columns_named(self, node: exp.Expression) -> list[str] | None:
        """The names of the columns a query gives, or None when one is hidden by a * of a
        table whose columns aren't known."""
        while isinstance(node, (exp.Union, exp.Intersect, exp.Except, exp.Subquery)):
            node = node.this
        if not isinstance(node, exp.Select):
            return None
        names = []
        for number, item in enumerate(node.expressions):
            if _is_star(item):
                columns = self.star_columns(node, item.table if isinstance(item, exp.Column)
                                            else "")
                if columns is None:
                    return None
                names += columns
                continue
            names.append(item.alias_or_name if isinstance(item, (exp.Alias, exp.Column))
                         else f"_c{number}")
        return names

    def star_columns(self, node: exp.Select, table: str) -> list[str] | None:
        """The columns a * of `table`, or of every table when it is "", gives in `node`, or
        None when one of them isn't known."""
        from_ = node.args.get("from_")
        reads = ([from_.this] if from_ else []) + [join.this for join in
                                                   node.args.get("joins") or []]
        names: list[str] = []
        for read in reads:
            if table and read.alias_or_name != table:
                continue
            if isinstance(read, exp.Subquery):
                columns = self.columns_named(read.this)
            elif isinstance(read, exp.Table) and not read.db and read.name in self.ctes:
                columns = self.ctes[read.name].columns
            elif isinstance(read, exp.Table):
                columns = self.columns_of(f"{read.db or self.database}.{read.name}")
            else:
                columns = None
            if columns is None:
                return None
            names += columns
        return names

    # --- Columns ----------------------------------------------------------------------------

    def column(self, node: exp.Column, scope: dict[str, _Source]) -> str:
        """A column of a table the query reads, as Python: alias.column. A bare Script tag,
        read as a name, is the value its TAGS entry stands for: script_tag(TAGS["NAME"])."""
        tag = tag_name(node.name)
        if tag is not None:
            return f"{self.use('script_tag')}(TAGS[{python_literal(tag)}])"
        name, table = node.name, node.table
        if table:
            source = scope.get(table)
            if source is None:
                raise Unconvertible(f"the column {table}.{name}, whose table the query doesn't "
                                    "read where it is used")
        else:
            having = [one for one in scope.values() if one.columns and name in one.columns]
            if len(having) == 1 or (not having and len(scope) == 1):
                source = having[0] if having else next(iter(scope.values()))
            else:
                raise Unconvertible(f"the column {name}, which names no table, and "
                                    + ("more than one table the query reads has" if having else
                                       "no table the query reads is known to have"))
        if "name_decision" in node.meta:
            return f"getattr({source.variable}, {node.meta['name_decision']})"
        if name.isidentifier() and not keyword.iskeyword(name):
            return f"{source.variable}.{name}"
        return f"getattr({source.variable}, {python_literal(name)})"

    def column_or_unchecked(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """A calculation as the Toolbox writes it, or, when no function does, an Unchecked
        expression holding its Hive."""
        try:
            return self.value(node, scope)
        except Unconvertible as why:
            return self.unchecked(node, scope, "unchecked_column", str(why))

    def conditions(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """A WHERE, HAVING or ON, as one Condition, or several WHERE takes one after another."""
        parts = list(node.flatten()) if isinstance(node, exp.And) else [node]
        written = [self.condition_or_unchecked(part, scope) for part in parts]
        if len(written) == 1:
            return written[0]
        return f"{self.use('all_of')}(\n" + "".join(f"    {_indented(part, 4)},\n"
                                                    for part in written) + ")"

    def condition_or_unchecked(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """A condition as the Toolbox writes it, or, when no function does, an Unchecked
        expression holding its Hive."""
        try:
            return self.condition(node, scope)
        except Unconvertible as why:
            return self.unchecked(node, scope, "unchecked_condition", str(why))

    def unchecked(self, node: exp.Expression, scope: dict[str, _Source], function: str,
                  why: str) -> str:
        """An Unchecked expression: the piece's Hive, each column in it a {placeholder} bound
        to the Column, and a finding saying why it stays Hive."""
        if any(isinstance(part, (exp.Select, exp.Subquery)) for part in node.walk()):
            raise Unconvertible(f"{why}; and an Unchecked expression can't hold it, as it "
                                "reads a table of its own")
        piece = node.copy()
        bound: dict[str, str] = {}
        for number, column in enumerate(list(piece.find_all(exp.Column))):
            if isinstance(column.this, exp.Star):
                raise Unconvertible(f"{why}; and an Unchecked expression can't hold a *")
            name = _python_name(column.name)
            while name in bound and bound[name] != self.column(column, scope):
                name = f"{name}_{number}"
            bound[name] = self.column(column, scope)
            marker = "__placeholder_" + name + "__"
            column.replace(exp.Var(this=marker))
        text = unchecked_expression_text(sql_text(piece))
        text = re.sub(r"__placeholder_(\w+?)__", r"{\1}", text)
        self.note_finding(node, "unchecked",
                          f"{sql_text(node)} stays Hive, in {function}(...): {why}")
        arguments = "".join(f", {name}={value}" for name, value in bound.items())
        return f"{self.use(function)}({python_literal(text)}{arguments})"

    # --- Values -----------------------------------------------------------------------------

    def value(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """A Column's Python: a column, a literal, or a calculation the Toolbox writes."""
        literal = python_of_literal(node)
        if literal is not None:
            return literal
        for kinds, write in self._writers():
            if isinstance(node, kinds):
                return write(node, scope)
        if isinstance(node, exp.Coalesce) and len(node.expressions) == 1:
            return (f"{self.use('fill_null')}({self.column_or_unchecked(node.this, scope)}, "
                    f"{self.column_or_unchecked(node.expressions[0], scope)})")
        if isinstance(node, exp.Func):
            return self.function(node, scope)
        raise Unconvertible("no Toolbox function writes it yet")

    def _writers(self) -> list[tuple[type | tuple[type, ...],
                                     Callable[[exp.Expression, dict[str, _Source]], str]]]:
        """What writes each kind of piece value() takes, first match wins: a Window before
        the function it holds, a Count before the aggregates."""
        return [
            (exp.Paren, self.bracketed),
            (exp.Column, self.column),
            (exp.Null, self.null),
            (tuple(_BINARY), self.arithmetic),
            (exp.Window, self.windowed),
            (exp.Count, self.count),
            (tuple(_AGGREGATES), self.aggregate),
            (exp.Case, self.case),
            (exp.If, self.if_else),
        ]

    def bracketed(self, node: exp.Paren, scope: dict[str, _Source]) -> str:
        """A calculation in round brackets, kept in them."""
        return f"({self.column_or_unchecked(node.this, scope)})"

    def null(self, node: exp.Null, scope: dict[str, _Source]) -> str:
        """NULL, which is Python's None."""
        return "None"

    def arithmetic(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """+, -, * or /, written in Python as in Hive. Where it is of values alone, each text
        is written as the number Hive 3 reads it as (replace_text_in_arithmetic), so Python
        works it out as Hive does: '3' + 1 is 3.0 + 1, 4.0, where Python's own + would stop,
        and '1' + '2' is 1.0 + 2.0, 3.0, where it would join them into '12'."""
        if _is_values_alone(node):
            read = replace_text_in_arithmetic(node.copy())
            if any(isinstance(part, exp.Null) for part in read.walk()):
                raise Unconvertible(f"Hive reads a text in {sql_text(node)} as NULL, which no "
                                    "Toolbox function writes")
            node = read
        return (f"{self.column_or_unchecked(node.this, scope)} {_BINARY[type(node)]} "
                f"{self.column_or_unchecked(node.expression, scope)}")

    def if_else(self, node: exp.If, scope: dict[str, _Source]) -> str:
        """IF(condition, a, b) as if_else(...), its b NULL where it has none."""
        return (f"{self.use('if_else')}({self.condition_or_unchecked(node.this, scope)}, "
                f"{self.column_or_unchecked(node.args['true'], scope)}, "
                f"{self.column_or_unchecked(node.args.get('false') or exp.Null(), scope)})")

    def count(self, node: exp.Count, scope: dict[str, _Source]) -> str:
        """COUNT(*) as count_rows(), COUNT(CASE WHEN c THEN 1 END) as count_rows(where=c),
        COUNT(DISTINCT x) as count_distinct(x), and any other COUNT as hive_function."""
        inner = node.this
        if isinstance(inner, exp.Star):
            return f"{self.use('count_rows')}()"
        if isinstance(inner, exp.Distinct):
            if len(inner.expressions) != 1:
                raise Unconvertible("no Toolbox function counts the distinct values of more "
                                    "than one column")
            return f"{self.use('count_distinct')}({self.value(inner.expressions[0], scope)})"
        counted = _counted_where(inner)
        if counted is not None:
            return self.count_rows_where(counted, scope)
        return f"{self.use('hive_function')}(\"count\", {self.value(inner, scope)})"

    def aggregate(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """sum_of, average_of, min_of or max_of; one over a CASE with one WHEN and no ELSE is
        the aggregate's where=, as the Toolbox writes it, and a SUM of 1 there is a count."""
        inner = node.this
        if (isinstance(inner, exp.Case) and len(inner.args.get("ifs") or []) == 1
                and not inner.args.get("default") and not inner.this):
            branch = inner.args["ifs"][0]
            where = self.condition_or_unchecked(branch.this, scope)
            if isinstance(node, exp.Sum) and python_of_literal(branch.args["true"]) == "1":
                return self.count_where(node, where)
            name = self.use(_AGGREGATES[type(node)])
            return (f"{name}({self.column_or_unchecked(branch.args['true'], scope)}, "
                    f"where={where})")
        name = self.use(_AGGREGATES[type(node)])
        return f"{name}({self.column_or_unchecked(inner, scope)})"

    def count_where(self, node: exp.Sum, where: str) -> str:
        """SUM(CASE WHEN c THEN 1 END), the number of rows where c holds, as
        count_rows(where=c). Inside COALESCE(..., 0) it gives the same rows; bare, it gives 0
        where the SUM gave NULL, for a group with no such row, and the scan says so."""
        finding = (f"{sql_text(node)} becomes count_rows(where=...), a count of the rows "
                   "its condition keeps")
        rows_may_differ = not _is_filled_with_zero(node)
        if rows_may_differ:
            finding += ": it gives 0 where the SUM gave NULL, for a group where it keeps no row"
        self.note_finding(node, "changed", finding, rows_may_differ=rows_may_differ)
        return f"{self.use('count_rows')}(where={where})"

    def case(self, node: exp.Case, scope: dict[str, _Source]) -> str:
        """CASE as mapped(...), if_else(...) or first_match(...).

        It is mapped(...) when it looks one column's plain values up, and if_else(...) with
        one WHEN."""
        branches = node.args.get("ifs") or []
        default = node.args.get("default")
        otherwise = f", otherwise={self.column_or_unchecked(default, scope)}" if default else ""
        # CASE x WHEN 1 THEN ... says the same as CASE WHEN x = 1 THEN ...
        keyed = [(exp.EQ(this=node.this.copy(), expression=branch.this.copy())
                  if node.this is not None else branch.this, branch.args["true"])
                 for branch in branches]
        looked_up = [compared for compared, then in keyed
                     if isinstance(compared, exp.EQ) and python_of_literal(compared.expression)
                     and python_of_literal(then)]
        if (len(looked_up) == len(keyed) and (node.this is not None or len(keyed) > 1)
                and len({sql_text(compared.this) for compared in looked_up}) == 1):
            return self.mapped(keyed, otherwise, node, scope)
        if len(keyed) == 1:
            condition, then = keyed[0]
            return (f"{self.use('if_else')}({self.condition_or_unchecked(condition, scope)}, "
                    f"{self.column_or_unchecked(then, scope)}, "
                    f"{self.column_or_unchecked(default, scope) if default else 'None'})")
        pairs = [f"({self.condition_or_unchecked(condition, scope)}, "
                 f"{self.column_or_unchecked(then, scope)})" for condition, then in keyed]
        listed = "[\n" + "".join(f"    {_indented(pair, 4)},\n" for pair in pairs) + "]"
        self.note_finding(node, "changed", f"the CASE WHEN chain of {len(pairs)} conditions "
                          "becomes first_match(...), which tries them in order, as CASE does")
        return f"{self.use('first_match')}({_indented(listed, 0)}{otherwise})"

    def mapped(self, keyed: list[tuple[exp.Expression, exp.Expression]], otherwise: str,
               node: exp.Case, scope: dict[str, _Source]) -> str:
        """A CASE comparing one column with plain values, each giving a plain value:
        mapped(column, A_NAMED_DICT)."""
        column = keyed[0][0].this
        pairs = [f"{python_of_literal(compared.expression)}: {python_of_literal(then)}"
                 for compared, then in keyed]
        looked_up = self.value(column, scope)
        named = node.parent.alias if isinstance(node.parent, exp.Alias) else ""
        key = column.name if isinstance(column, exp.Column) else "value"
        wanted = f"{named}_by_{key}" if named else f"{key}_names"
        value = "{\n" + "".join(f"    {pair},\n" for pair in pairs) + "}"
        constant = self.constant(wanted, value, node, f"the CASE on {sql_text(column)}")
        if node.this is None:
            self.note_finding(node, "changed", f"the CASE WHEN {sql_text(column)} = ... "
                              "becomes mapped(...), which the Toolbox writes as CASE "
                              f"{sql_text(column)} WHEN ..., the same lookup")
        return f"{self.use('mapped')}({looked_up}, {constant}{otherwise})"

    def function(self, node: exp.Func, scope: dict[str, _Source]) -> str:
        """A Hive function the Toolbox doesn't wrap, as hive_function(...), when its call
        writes back to the same Hive; else it stays an Unchecked expression."""
        if isinstance(node, exp.TsOrDsAdd):
            return self.days_moved(node, scope)
        written = sql_text(node)
        called = re.match(r"(\w+)\(", written)
        if isinstance(node, exp.Anonymous):
            arguments = list(node.expressions)
        else:
            arguments = []
            for part in node.arg_types:
                given = node.args.get(part)
                if given is not None:
                    arguments += given if isinstance(given, list) else [given]
        # sqlglot keeps some settings of its own beside the arguments, as True or False.
        arguments = [one for one in arguments if not isinstance(one, bool)]
        if not called or not all(isinstance(one, exp.Expression)
                                 and not isinstance(one, exp.DataType) for one in arguments):
            raise Unconvertible(f"no Toolbox function writes {_call_name(node)} yet, and "
                                "hive_function(...) writes only calls such as name(a, b)")
        name = called.group(1).lower()
        again = exp.Anonymous(this=name, expressions=[one.copy() for one in arguments])
        try:
            read_again = read_hive(sql_text(again))[0]
        except sqlglot.errors.ParseError:
            read_again = None
        if read_again is None or sql_text(read_again) != written:
            raise Unconvertible(f"no Toolbox function writes {_call_name(node)} yet, and "
                                "hive_function(...) would write it differently")
        values = [self.column_or_unchecked(one, scope) for one in arguments]
        self.note_finding(node, "changed", f"{name}(...) is a Hive function no Toolbox "
                          f'function wraps: hive_function("{name}", ...) writes it')
        arguments = "".join(", " + v for v in values)
        return f"{self.use('hive_function')}({python_literal(name)}{arguments})"

    def days_moved(self, node: exp.TsOrDsAdd, scope: dict[str, _Source]) -> str:
        """Hive's date_add(day, n) or date_sub(day, n), which sqlglot reads as one function
        with a unit, DAY, beside its two arguments, date_sub's n as n * -1: written as the
        two-argument Hive call it was, through hive_function(...)."""
        unit = node.args.get("unit")
        if unit is not None and unit.name.upper() != "DAY":
            raise Unconvertible(f"no Toolbox function writes {_call_name(node)} in "
                                f"{unit.name} yet")
        days = node.expression
        name = "date_add"
        negated = (isinstance(days, exp.Mul) and isinstance(days.expression, exp.Neg)
                   and days.expression.this == exp.Literal.number(1))
        if negated:
            name, days = "date_sub", days.this
        values = [self.column_or_unchecked(node.this, scope),
                  self.column_or_unchecked(days, scope)]
        self.note_finding(node, "changed", f"{name}(...) is a Hive function no Toolbox "
                          f"function wraps: hive_function({python_literal(name)}, ...) "
                          "writes it")
        return f"{self.use('hive_function')}({python_literal(name)}, {', '.join(values)})"

    def windowed(self, node: exp.Window, scope: dict[str, _Source]) -> str:
        """A function OVER (...): the Toolbox's own, with over=window(...)."""
        over = self.window(node, scope)
        inner = node.this
        if isinstance(inner, exp.RowNumber):
            return f"{self.use('row_number')}(over={over})"
        if isinstance(inner, exp.Anonymous) and inner.name.lower() in ("rank", "dense_rank"):
            return f"{self.use(inner.name.lower())}(over={over})"
        if isinstance(inner, (exp.Lag, exp.Lead)):
            name = "lag" if isinstance(inner, exp.Lag) else "lead"
            steps = inner.args.get("offset")
            far = ""
            if steps:
                way = "back" if name == "lag" else "ahead"
                far = f", {way}={steps.this}"
            if inner.args.get("default"):
                raise Unconvertible(f"{name} doesn't take a default value yet")
            return f"{self.use(name)}({self.value(inner.this, scope)}, over={over}{far})"
        if isinstance(inner, exp.Count):
            return self.windowed_count(inner, over, scope)
        if type(inner) in _AGGREGATES:
            return (f"{self.use(_AGGREGATES[type(inner)])}({self.value(inner.this, scope)}, "
                    f"over={over})")
        if isinstance(inner, (exp.FirstValue, exp.LastValue)):
            name = "first_value" if isinstance(inner, exp.FirstValue) else "last_value"
            return f"{self.use(name)}({self.value(inner.this, scope)}, over={over})"
        raise Unconvertible(f"no Toolbox function writes {_call_name(inner)} OVER (...) yet")

    def windowed_count(self, node: exp.Count, over: str, scope: dict[str, _Source]) -> str:
        """COUNT(*) OVER (...) as count_rows(over=...), and COUNT(CASE WHEN c THEN 1 END)
        OVER (...), a count of the rows where c holds, as count_rows(where=c, over=...)."""
        if isinstance(node.this, exp.Star):
            return f"{self.use('count_rows')}(over={over})"
        counted = _counted_where(node.this)
        if counted is None:
            raise Unconvertible(f"no Toolbox function writes {_call_name(node)} OVER (...) yet")
        return self.count_rows_where(counted, scope, over)

    def count_rows_where(self, counted: exp.Expression, scope: dict[str, _Source],
                         over: str = "") -> str:
        """count_rows(where=...) of the condition `counted`, over `over`, a window(...), when
        given."""
        windowed = ""
        if over:
            windowed = f", over={over}"
        return (f"{self.use('count_rows')}(where={self.condition_or_unchecked(counted, scope)}"
                f"{windowed})")

    def window(self, node: exp.Window, scope: dict[str, _Source]) -> str:
        """The OVER (...) of a window function, as window(...)."""
        parts = []
        if node.args.get("partition_by"):
            parts.append("PARTITION_BY=" + _python_list(
                [self.value(one, scope) for one in node.args["partition_by"]]))
        if node.args.get("order"):
            parts.append("ORDER_BY=" + _python_list(
                [self.ordering(one, scope) for one in node.args["order"].expressions]))
        spec = node.args.get("spec")
        if spec is not None:
            if (spec.args.get("kind") or "").upper() != "ROWS":
                raise Unconvertible("window(...) writes ROWS frames only, not RANGE")
            start, end = self.frame_end(spec, "start"), self.frame_end(spec, "end")
            parts.append(f"rows=({start}, {end})")
        return f"{self.use('window')}({', '.join(parts)})"

    @staticmethod
    def frame_end(spec: exp.Expression, end: str) -> str:
        """One end of ROWS BETWEEN ... AND ...: rows back as a negative number, rows ahead as
        a positive one, the current row as 0 and an unbounded end as None."""
        value, side = spec.args.get(end), (spec.args.get(f"{end}_side") or "").upper()
        if isinstance(value, str) and value.upper() == "UNBOUNDED":
            return "None"
        if isinstance(value, str) and value.upper() == "CURRENT ROW":
            return "0"
        number = int(value.this) if isinstance(value, exp.Literal) else None
        if number is None:
            raise Unconvertible("window(...) takes frame ends counted in rows only")
        return str(-number if side == "PRECEDING" else number)

    # --- Conditions -------------------------------------------------------------------------

    def condition(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """A Condition's Python, from the Toolbox's condition functions."""
        if isinstance(node, exp.Paren):
            return self.condition(node.this, scope)
        if isinstance(node, (exp.And, exp.Or)):
            name = "all_of" if isinstance(node, exp.And) else "any_of"
            parts = [self.condition_or_unchecked(part, scope) for part in node.flatten()]
            return (f"{self.use(name)}(\n" + "".join(f"    {_indented(part, 4)},\n"
                                                     for part in parts) + ")")
        if type(node) in _COMPARISONS:
            return self.comparison(node, scope)
        if isinstance(node, exp.Between):
            return (f"{self.use('between')}({self.value(node.this, scope)}, "
                    f"{self.value(node.args['low'], scope)}, "
                    f"{self.value(node.args['high'], scope)})")
        return self.in_null_not_or_like(node, scope)

    def in_null_not_or_like(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """IN, IS NULL, NOT or LIKE, as the condition function that writes it."""
        if isinstance(node, exp.In):
            return self.in_list(node, scope, "is_in")
        if isinstance(node, exp.Is) and isinstance(node.expression, exp.Null):
            return f"{self.use('is_null')}({self.value(node.this, scope)})"
        if isinstance(node, exp.Not):
            return self.negated(node.this, scope)
        if isinstance(node, exp.Like):
            return self.like(node, scope)
        raise Unconvertible("no condition function writes it yet")

    def comparison(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """=, !=, >, >=, < or <= as equals(...) and its like, the column first."""
        name, swapped = _COMPARISONS[type(node)]
        left, right = node.this, node.expression
        if isinstance(left, exp.Null) or isinstance(right, exp.Null):
            raise Unconvertible("a comparison with NULL is never true, and no condition "
                                "function writes one")
        if _is_plain_value(left) and not _is_plain_value(right):
            left, right, name = right, left, swapped
        if _is_plain_value(left):
            raise Unconvertible("no condition function compares two plain values")
        return f"{self.use(name)}({self.value(left, scope)}, {self.value(right, scope)})"

    def in_list(self, node: exp.In, scope: dict[str, _Source], name: str) -> str:
        """IN (...) as is_in, or is_not_in under NOT; a long list a named constant."""
        if node.args.get("query"):
            raise Unconvertible("no condition function writes IN (SELECT ...): SEMI_JOIN(...) "
                                "writes it as a join")
        values = [python_of_literal(one) for one in node.expressions]
        if None in values:
            raise Unconvertible("is_in(...) takes a list of plain values only")
        listed = _python_list(values)
        if len(values) >= LONG_LIST:
            column = node.this.name if isinstance(node.this, exp.Column) else "listed"
            listed = self.constant(f"{column}_values", _python_list(values), node,
                                   f"the IN list of {len(values)} values")
        return f"{self.use(name)}({self.value(node.this, scope)}, {listed})"

    def negated(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """NOT IN, IS NOT NULL, NOT of a comparison as its opposite, and NOT of AND or OR as
        the opposite of each part, as the condition functions that say each. Each keeps the
        rows NOT keeps, a NULL's too: NOT (a > b) and a <= b are both unknown for a NULL."""
        if isinstance(node, exp.Paren):
            return self.negated(node.this, scope)
        if isinstance(node, exp.Not):
            return self.condition(node.this, scope)
        if isinstance(node, exp.In):
            return self.in_list(node, scope, "is_not_in")
        if isinstance(node, exp.Is) and isinstance(node.expression, exp.Null):
            return f"{self.use('is_not_null')}({self.value(node.this, scope)})"
        if type(node) in _OPPOSITES:
            opposite = _OPPOSITES[type(node)](this=node.this, expression=node.expression)
            return self.comparison(opposite, scope)
        if isinstance(node, (exp.And, exp.Or)):
            # De Morgan: NOT (a AND b) is NOT a OR NOT b, and NOT (a OR b) NOT a AND NOT b; a
            # part no function says NOT of stays Hive alone, as NOT of it.
            name = "any_of" if isinstance(node, exp.And) else "all_of"
            parts = [self.condition_or_unchecked(exp.Not(this=exp.Paren(this=part.copy())),
                                                 scope)
                     for part in node.flatten()]
            return (f"{self.use(name)}(\n" + "".join(f"    {_indented(part, 4)},\n"
                                                     for part in parts) + ")")
        raise Unconvertible("no condition function writes NOT of it yet")

    def like(self, node: exp.Like, scope: dict[str, _Source]) -> str:
        """LIKE 'x%' as starts_with, LIKE '%x%' as contains."""
        pattern = node.expression
        if isinstance(pattern, exp.Literal) and pattern.is_string:
            text = pattern.this
            inner = text.strip("%")
            if "%" not in inner and "_" not in inner and inner:
                if text == f"{inner}%":
                    return (f"{self.use('starts_with')}({self.value(node.this, scope)}, "
                            f"{python_literal(inner)})")
                if text == f"%{inner}%":
                    return (f"{self.use('contains')}({self.value(node.this, scope)}, "
                            f"{python_literal(inner)})")
        raise Unconvertible("starts_with(...) and contains(...) write only LIKE 'x%' and "
                            "LIKE '%x%'")

    # --- GROUP BY and ORDER BY ----------------------------------------------------------------

    def grouped(self, node: exp.Expression, scope: dict[str, _Source],
                named: dict[str, str]) -> str:
        """One thing GROUP BY groups by: a column, a name the SELECT gives, or a calculation."""
        if isinstance(node, exp.Column):
            return self.column(node, scope)
        if sql_text(node) in named:
            return named[sql_text(node)]
        return self.column_or_unchecked(node, scope)

    def group(self, node: exp.Group, scope: dict[str, _Source]) -> str:
        """GROUP BY as GROUP_BY(...), with its subtotals in either of Hive's forms."""
        # A calculation the SELECT names is grouped by that name, as GROUP_BY takes it.
        named = {sql_text(item.this): item.meta.get("name_decision", python_literal(item.alias))
                 for item in node.parent.expressions if isinstance(item, exp.Alias)}
        plain = [one for one in node.expressions
                 if not isinstance(one, (exp.Rollup, exp.Cube, exp.GroupingSets))]
        inside = [one for one in node.expressions if one not in plain]
        # Hive's older form: GROUP BY a, b WITH ROLLUP, WITH CUBE, or GROUPING SETS (...).
        after = []
        for part in ("rollup", "cube", "grouping_sets"):
            given = node.args.get(part)
            if isinstance(given, list):
                after += [(part, one) for one in given]
            elif given:
                after.append((part, given))
        if len(inside) + len(after) > 1:
            raise Unconvertible("GROUP_BY takes one rollup, cube or grouping_sets")
        items = [self.grouped(one, scope, named) for one in plain]
        if inside or after:
            items = self.subtotals(node, inside, after, plain, items, scope, named)
        return f"{self.use('GROUP_BY')}({', '.join(items)})"

    def subtotals(self, node: exp.Group, inside: list[exp.Expression],
                  after: list[tuple[str, exp.Expression | bool]], plain: list[exp.Expression],
                  items: list[str], scope: dict[str, _Source], named: dict[str, str]
                  ) -> list[str]:
        """GROUP_BY's items with its subtotals: ROLLUP (a, b) beside its plain columns, as
        rollup(a, b) is; GROUP BY a, b WITH ROLLUP, all its columns rolled up; and
        GROUP BY a, b GROUPING SETS (...), whose sets name every one of its columns."""
        if inside:
            one = inside[0]
            kind = {exp.Rollup: "rollup", exp.Cube: "cube"}.get(type(one), "grouping_sets")
            sets = list(one.expressions)
        else:
            kind, one = after[0]
            sets = list(one.expressions) if isinstance(one, exp.Expression) else []
            if kind != "grouping_sets":
                sets, items = plain, []
            else:
                listed = set()
                for each in sets:
                    listed |= {sql_text(column) for column in _grouping_set_columns(each)}
                if listed != {sql_text(column) for column in plain}:
                    raise Unconvertible("grouping_sets(...) groups by the columns its sets "
                                        "name, and this GROUP BY names others too")
                items = []
        if not sets:
            raise Unconvertible(f"{kind}(...) needs a column")
        if kind == "grouping_sets":
            each_set = []
            for each in sets:
                columns = [self.grouped(column, scope, named)
                           for column in _grouping_set_columns(each)]
                each_set.append("[" + ", ".join(columns) + "]")
            written = ", ".join(each_set)
        else:
            written = ", ".join(self.grouped(column, scope, named) for column in sets)
        call = f"{self.use(kind)}({written})"
        if kind != "grouping_sets":
            self.note_finding(node, "changed", f"{sql_text(node)} becomes "
                              f"GROUP_BY({', '.join([*items, call])}), which the Toolbox "
                              "writes as the GROUPING SETS it stands for")
        return [*items, call]

    def order(self, node: exp.Order, scope: dict[str, _Source],
              outputs: list[tuple[str, str]]) -> str:
        """ORDER BY as ORDER_BY(...): by a name, a position or a column."""
        names = {name for _, name in outputs}
        decisions = node.parent.meta.get("output_names", {})
        items = []
        for ordered in node.expressions:
            target = ordered.this
            if isinstance(target, exp.Column) and not target.table and target.name in names:
                written = decisions.get(target.name, python_literal(target.name))
            elif isinstance(target, exp.Literal) and not target.is_string:
                name = outputs[int(target.this) - 1][1]
                written = decisions.get(name, python_literal(name))
            else:
                written = self.value(target, scope)
            items.append(f"{self.use('descending')}({written})" if ordered.args.get("desc")
                         else written)
        return f"{self.use('ORDER_BY')}({', '.join(items)})"

    def ordering(self, node: exp.Ordered, scope: dict[str, _Source]) -> str:
        """One ORDER BY of a window, descending(...) when it sorts down."""
        written = self.value(node.this, scope)
        return f"{self.use('descending')}({written})" if node.args.get("desc") else written

    # --- CTEs -------------------------------------------------------------------------------

    def add_cte(self, node: exp.CTE) -> None:
        """One CTE: a Derived table, or, when no Statement can be it, an Unchecked derived
        table holding its Hive."""
        name = node.alias
        variable = self.fresh(name)
        columns = self.columns_named(node.this)
        try:
            value = f"{self.use('derived')}({python_literal(name)}, {self.query(node.this)})"
        except Unconvertible as why:
            if columns is None:
                raise Unconvertible(f"the CTE {name} can't be a Statement ({why}), and a * "
                                    "of a table with no Table reference yet hides its "
                                    "columns") from why
            value = self.unchecked_derived_call(name, node.this, columns)
            self.note_finding(node, "unchecked", f"the CTE {name} stays Hive, in "
                              f"unchecked_derived(...): {why}")
        self.result.assignments.append((variable, value))
        self.ctes[name] = _Source(variable, columns)

    def unchecked_derived_call(self, name: str, query: exp.Expression,
                               columns: list[str]) -> str:
        """The Python of an Unchecked derived table holding a query's Hive: when it only lists
        rows typed in, with the types and the Key its rows show."""
        text = sql_text(query, pretty=True)
        types = _types_of_rows_typed_in(query)
        listed = "{\n" + "".join(
            f"    {python_literal(column)}: {python_literal(types.get(column))},\n"
            for column in columns) + "}"
        key = [python_literal(each) for each in _key_of_rows_typed_in(query, columns)]
        keyed = f", key={_python_list(key)}" if key else ""
        return (f"{self.use('unchecked_derived')}({python_literal(name)}, "
                f"{python_literal(text)}, columns={listed}{keyed})")


def _rows_typed_in(query: exp.Expression) -> list[tuple[str, ...]] | None:
    """Each row of a query that only lists values typed in, as SELECT 'a' AS team UNION ALL
    SELECT 'b' does, each value as Python source, a number written one way, so 1 and 1.0 are
    one value, as Hive compares them; None for any other query."""
    if isinstance(query, exp.Union):
        first, rest = _rows_typed_in(query.this), _rows_typed_in(query.expression)
        return None if first is None or rest is None else first + rest
    if not isinstance(query, exp.Select) or query.args.get("from_"):
        return None
    values = tuple(_compared_as_hive(python_of_literal(item.unalias()))
                   for item in query.expressions)
    return None if None in values else [values]


def _types_of_rows_typed_in(query: exp.Expression) -> dict[str, str | None]:
    """Each column's type of a query that only lists rows typed in, such as {"team":
    "string"}, as Hive types its values: None for a column whose rows' values differ in type,
    such as 1 and 2.5; none for any other query."""
    if _rows_typed_in(query) is None:
        return {}
    names = [item.alias_or_name for item in _rows_of(query)[0].expressions]
    types: dict[str, str | None] = {}
    for row in _rows_of(query):
        typed = typed_hive(row.copy(), {})
        for name, select in zip(names, typed.selects, strict=False):
            found = _HIVE_TYPES.get(select.type.this) if select.type is not None else None
            types[name] = found if types.get(name, found) == found else None
    return types


def _rows_of(query: exp.Expression) -> list[exp.Select]:
    """Each SELECT of a UNION, as its rows are listed, or the one query."""
    if isinstance(query, exp.Union):
        return _rows_of(query.this) + _rows_of(query.expression)
    return [query]


def _compared_as_hive(value: str | None) -> str | None:
    """A typed-in value's Python source as Hive compares it: a number's written one way."""
    if value is None or value[0] in "'\"" or value in ("True", "False"):
        return value
    return repr(float(value))


def _key_of_rows_typed_in(query: exp.Expression, columns: list[str]) -> list[str]:
    """The Key of a CTE of rows typed in: its first column when no value of it repeats, else
    every column when no row repeats; none for any other query, or rows that repeat."""
    rows = _rows_typed_in(query)
    if not rows or any(len(row) != len(columns) for row in rows):
        return []
    if len({row[0] for row in rows}) == len(rows):
        return columns[:1]
    return list(columns) if len(set(rows)) == len(rows) else []


def _grouping_set_columns(each: exp.Expression) -> list[exp.Expression]:
    """The columns of one of GROUPING SETS: a set's in brackets, or a lone column, its brackets
    taken off."""
    if isinstance(each, exp.Tuple):
        return list(each.expressions)
    return [each.unnest()]


# A refusal's opt-out, as its four-part message ends: the call it names, the first thing that
# call was given, and the keyword that opts out, such as FROM(r, reads_all_partitions=True).
_OPT_OUT = re.compile(r"Opt-out:\s+(?P<call>\w+)\((?P<first>[^,)\n]*)"
                      r"[^\n]*?(?P<keyword>\w+)=True\)")
# The mark a Conversion leaves on each opt-out it adds, for you to decide.
CONVERSION_MARK = "# CONVERSION: {keyword}=True, as the original did; check it"


def _closing(text: str, opening: int) -> int:
    """Where the bracket opened at `opening` closes, passing over strings."""
    depth, quote, at = 0, "", opening
    while at < len(text):
        character = text[at]
        if quote:
            if character == "\\":
                at += 1
            elif character == quote:
                quote = ""
        elif character in "\"'":
            quote = character
        elif character in "([{":
            depth += 1
        elif character in ")]}":
            depth -= 1
            if depth == 0:
                return at
        at += 1
    raise ValueError("an unclosed bracket")


def with_opt_out(logic: str, refusal: str) -> tuple[str, str] | None:
    """The Conversion's Python with the opt-out a Guard's or Load limit's refusal names added to
    the call it names, marked `# CONVERSION:` above its line, and what was added; None when the
    refusal names no opt-out the Python can take, or the call already has it."""
    found = _OPT_OUT.search(refusal)
    if found is None:
        return None
    call, first, keyword_ = found["call"], found["first"].strip(), found["keyword"]
    starts = [one.start() for one in re.finditer(rf"\b{call}\(", logic)]
    # A refusal that names no table, as ORDER_BY(...)'s and statement(...)'s, is the outermost
    # Statement's, written last: converted()'s.
    for start in (reversed(starts) if first == "..." else starts):
        close = _closing(logic, start + len(call))
        given = logic[start + len(call) + 1:close].strip()
        if f"{keyword_}=" in given or (first != "..." and not re.match(
                rf"{re.escape(first)}\s*[,)]?", given + ")")):
            continue
        line_start = logic.rfind("\n", 0, start) + 1
        indent = logic[line_start:len(logic) - len(logic[line_start:].lstrip(" "))]
        before = logic[:close]
        if before.rstrip(" ").endswith("\n"):
            close_line = before.rfind("\n") + 1
            added = (logic[:close_line] + " " * (close - close_line + 4) + f"{keyword_}=True,\n"
                     + logic[close_line:])
        else:
            added = before + f", {keyword_}=True" + logic[close:]
        mark = indent + CONVERSION_MARK.format(keyword=keyword_) + "\n"
        what_was_added = f"{call}({first}, {keyword_}=True)"
        return added[:line_start] + mark + added[line_start:], what_was_added
    return None


def _partition_given(name: str, value: exp.Expression) -> str:
    """The Python of the value an INSERT's PARTITION(...) gives the column `name`: a literal's,
    or a bare Script tag's, its TAGS entry through script_tag, as a bare tag stands anywhere
    else. Refused for anything else."""
    if isinstance(value, exp.Column) and tag_name(value.name) is not None:
        return f"script_tag(TAGS[{python_literal(tag_name(value.name))}])"
    python = python_of_literal(value)
    if python is None:
        raise ConversionRefused(f"its PARTITION gives {name} the value {sql_text(value)}, not "
                                "a plain one")
    return python


def _note_insert(node: exp.Insert, result: ConvertedQuery, text: str) -> exp.Expression:
    """Note what an INSERT wrote, and how, and give back the query it wrote: INSERT INTO or
    INSERT OVERWRITE, with or without TABLE, PARTITION(...) with values or without, and a
    list of the table's columns. Your own Saved table is written in the same way instead."""
    target = node.this
    if isinstance(target, exp.Directory):
        raise ConversionRefused(f"it writes files into {sql_text(target)}, not a "
                                "table, so there is no Saved table to convert it into")
    if not isinstance(node.expression, (exp.Select, exp.Union, exp.Intersect, exp.Except,
                                        exp.Subquery)):
        raise ConversionRefused(
            f"its INSERT writes {type(node.expression).__name__.upper()}, not a query: rows "
            "written into the Hive itself are kept as an Unchecked statement, "
            "unchecked_hive(...)")
    table = target.this if isinstance(target, exp.Schema) else target
    if isinstance(target, exp.Schema):
        result.insert_columns = [one.name for one in target.expressions]
    result.write = "INSERT_OVERWRITE" if node.args.get("overwrite") else "INSERT_INTO"
    named = table.copy()
    named.set("partition", None)
    result.written_table = exp.table_name(named)
    partition = table.args.get("partition")
    for part in (partition.expressions if partition is not None else []):
        if isinstance(part, exp.EQ):
            name = part.this.name
            result.static_partition[name] = _partition_given(name, part.expression)
        else:
            name = part.name
        result.partition_columns.append(name)
    wrote = f"its {result.write.replace('_', ' ')} {sql_text(table)}"
    query = node.expression
    if result.insert_columns:
        query = _query_named_by_its_list(node, text)
        wrote += (f", naming the columns {', '.join(result.insert_columns)}, which its SELECT "
                  "now names,")
    # The line of the table it writes, which is INSERT's: a WITH before it starts the node.
    result.findings.append(Finding(_hive_line(node.this, text), "dropped",
                                   f"{wrote} becomes your own Saved table's write, "
                                   f"{result.write}(...), with the same partitions"))
    return query


def _query_named_by_its_list(insert: exp.Insert, text: str) -> exp.Expression:
    """The query of an INSERT that lists its table's columns, each column it gives named as
    the list has it. Refused where the two don't pair one for one."""
    names = [one.name for one in insert.this.expressions]
    query = insert.expression.copy()
    if not _gives_one_each(query, names):
        raise ConversionRefused(f"its INSERT lists the columns {', '.join(names)}, and its "
                                "query doesn't give one column for each")
    _name_by_place(query, names, text, always=True)
    return query


def _selects_stacked(query: exp.Expression) -> list[exp.Select]:
    """Each SELECT a query's rows come from: the one it is, or each branch of its UNION,
    INTERSECT or EXCEPT, in order, their brackets taken off. [] for any other query."""
    if isinstance(query, exp.Subquery):
        return _selects_stacked(query.this)
    if isinstance(query, exp.SetOperation):
        return _selects_stacked(query.this) + _selects_stacked(query.expression)
    return [query] if isinstance(query, exp.Select) else []


def _gives_one_each(query: exp.Expression, names: list[str]) -> bool:
    """Whether each SELECT of a query gives one column for each of `names`, with no star."""
    selects = _selects_stacked(query)
    for select in selects:
        if (len(select.expressions) != len(names)
                or any(_is_star(item) for item in select.expressions)):
            return False
    return bool(selects)


def _name_by_place(query: exp.Expression, names: list[str], text: str, *,
                   always: bool = False) -> None:
    """Name each column a query gives as `names` has it, by place, in each branch of its UNION
    too, as Hive fills a table and joins a UNION; "" leaves a column as it is. What sorts,
    groups or filters by a name or a number the query gave reads the same column still.
    A column already of its name stays bare, but with `always`. Refused where a new name would
    change what the query sorts or filters by, or a number is past the last column, naming its
    line in `text`, the Hive."""
    selects = _selects_stacked(query)
    for union in _unions_over(query, selects):
        # An ORDER BY after a UNION sorts by the names its first branch gives.
        first_names = _output_names(_selects_stacked(union)[0])
        _sort_by_new_names(union, first_names, names, text, always)
    for select in selects:
        _name_select_by_place(select, names, text, always)


def _unions_over(query: exp.Expression, selects: list[exp.Select]) -> list[exp.Expression]:
    """Each UNION, INTERSECT, EXCEPT and pair of brackets that holds one of a query's stacked
    `selects`, and may sort their rows by a clause of its own."""
    unions = []
    for union in query.find_all(exp.SetOperation, exp.Subquery):
        if any(_is_within(select, union) for select in selects):
            unions.append(union)
    return unions


def _output_names(select: exp.Select) -> list[str]:
    """The name each column of a SELECT gives itself, in small letters, "" for none: its alias
    or a bare column's name. A CAST or a value typed in has none."""
    return [item.alias_or_name.lower() if isinstance(item, (exp.Alias, exp.Column)) else ""
            for item in select.expressions]


def _name_select_by_place(select: exp.Select, names: list[str], text: str,
                          always: bool) -> None:
    """Name one SELECT's columns as _name_by_place does."""
    items = [item.unalias() for item in select.expressions]
    was = _output_names(select)
    _group_by_expressions(select, items, text, always)
    by_expression = {old: item for old, item, new in zip(was, items, names, strict=True)
                     if old and _is_renamed(old, new, always)}
    # HAVING reads a name GROUP BY groups by as that column, before one the SELECT gives.
    group = select.args.get("group")
    for each in group.expressions if group is not None else []:
        if isinstance(each, exp.Column):
            by_expression[each.name.lower()] = each
    _read_outputs_again(select.args.get("having"), by_expression, was, names)
    _sort_by_new_names(select, was, names, text, always)
    named = []
    for item, old, new in zip(select.expressions, was, names, strict=True):
        if not _is_renamed(old, new, always):
            named.append(item)
        else:
            named.append(exp.alias_(item.unalias().copy(), name_in_hive(new)))
    select.set("expressions", named)


def _is_renamed(old: str, new: str, always: bool) -> bool:
    """Whether a column a SELECT names `old` is to be named `new`, "" being no name."""
    return bool(new) and (always or old != new.lower())


def _sort_by_new_names(query: exp.Expression, was: list[str], names: list[str],
                       text: str, always: bool) -> None:
    """Have what sorts or spreads a query's rows read each column by its new name, and, with
    `always`, by its name for its number in ORDER BY. A number in DISTRIBUTE BY or CLUSTER BY
    follows its column where one moves (_have_numbers_follow)."""
    by_name = {old: exp.column(name_in_hive(new)) for old, new in zip(was, names, strict=True)
               if old and _is_renamed(old, new, always)}
    order = query.args.get("order")
    for clause in ("order", "sort", "cluster", "distribute"):
        _read_outputs_again(query.args.get(clause), by_name, was, names)
    for each in list(order.expressions if order is not None else []):
        number = each.this if isinstance(each, exp.Ordered) else each
        if isinstance(number, exp.Literal) and number.is_int:
            name = names[_place_of(number, len(names), "ORDER BY", text)]
            if always:
                number.replace(exp.column(name_in_hive(name)))


def _numbers_of_places(clause: exp.Expression) -> list[exp.Literal]:
    """Each number a clause sorts, spreads or groups by, such as the 1 of GROUP BY 1, in its
    ROLLUP, CUBE or GROUPING SETS too, and not one inside a calculation."""
    holders = (exp.Rollup, exp.Cube, exp.GroupingSets, exp.Tuple, exp.Paren, exp.Ordered)
    numbers = []
    for number in clause.find_all(exp.Literal):
        holder = number.parent
        while isinstance(holder, holders):
            holder = holder.parent
        if number.is_int and holder is clause:
            numbers.append(number)
    return numbers


def _have_numbers_follow(query: exp.Expression, moved: dict[int, int]) -> None:
    """Have each number that stands for a column's place name its new place, by `moved`, from 1,
    in each SELECT of a query and after its UNION. Hive's manual (LanguageManual SortBy) reads
    a number in ORDER BY as a place, and since HIVE-28572 in DISTRIBUTE BY and CLUSTER BY too;
    before that it is a constant there, for which any other does as well. It takes SORT BY's
    columns by name, so a number there stays."""
    selects = _selects_stacked(query)
    for node in [*selects, *_unions_over(query, selects)]:
        for clause in ("group", "order", "distribute", "cluster"):
            if node.args.get(clause) is None:
                continue
            for number in _numbers_of_places(node.args[clause]):
                place = moved.get(int(number.name))
                if place is not None:
                    number.replace(exp.Literal.number(place))


def _place_of(number: exp.Literal, count: int, clause: str, text: str) -> int:
    """The place, from 0, of the column a number in ORDER BY or GROUP BY names. Refused when
    the SELECT, of `count` columns, has none there, naming its line in `text`."""
    if 1 <= int(number.name) <= count:
        return int(number.name) - 1
    raise ConversionRefused(f"its {clause} names column {number.name}, and its SELECT gives "
                            f"{counted(count, 'column')}", line=_hive_line(number, text))


def _group_by_expressions(query: exp.Select, items: list[exp.Expression], text: str,
                          always: bool) -> None:
    """Write each number in GROUP BY, as in GROUP BY 1, and in its ROLLUP, CUBE or GROUPING
    SETS, as the SELECT's column at that place, which may move with `always`. A number that
    names no column is refused either way."""
    group = query.args.get("group")
    if group is None:
        return
    for each in _numbers_of_places(group):
        item = items[_place_of(each, len(items), "GROUP BY", text)]
        if not always:
            continue
        if isinstance(item, exp.Literal):
            raise ConversionRefused("its GROUP BY names a column that is one fixed value "
                                    "by its number. Take that number out")
        each.replace(item.copy())


def _read_outputs_again(clause: exp.Expression | None, written: dict[str, exp.Expression],
                        was: list[str], names: list[str]) -> None:
    """In a clause that can read the SELECT's own columns, such as ORDER BY, write each one it
    names as `written` has it. A column of the tables, not one the SELECT named itself, `was`,
    is refused where `names` now gives its name to another. An aggregate and a window read the
    tables' columns alone, and a subquery its own."""
    if clause is None:
        return
    new_names = {name.lower() for name in names}
    for column in list(clause.find_all(exp.Column)):
        if column.table or column.find_ancestor(exp.AggFunc, exp.Window) is not None:
            continue
        subquery = column.find_ancestor(exp.Query)
        if subquery is not None and _is_within(subquery, clause):
            continue
        name = column.name.lower()
        if name in written:
            column.replace(written[name].copy())
        elif name in new_names and name not in was:
            raise ConversionRefused(f"its INSERT fills {name}, and its query sorts or filters "
                                    f"by another {name}. Give the query's own columns the "
                                    "names of the table's")


def _note_what_it_reads(converter: _Converter, whole: exp.Expression,
                        insert: exp.Insert | None) -> None:
    """Note the tables, variables and Script tags a query reads, and the tags in its INSERT's
    PARTITION(...), when it has one: a tag there is one of the table's, though the query may
    hold none."""
    converter.note_tables_read(whole)
    converter.note_variables()
    if insert is not None:
        converter.note_tags(insert.this)
    converter.note_tags(whole)


# Hive's FROM ... INSERT ... INSERT, which a Conversion refuses, saying what to do instead.
_SEVERAL_INSERTS = ("it is one FROM with {count} INSERTs, into {targets}, and a Conversion "
                    "of one query reads one: write each INSERT as a query of its own, FROM "
                    "first")


def _trees_of(text: str, script: str = "", first_line: int = 1) -> list[exp.Expression]:
    """Hive someone else wrote, read by sqlglot as read_hive reads it, but each bare Script
    tag read as a name in backticks. Refused where text starts as a tag does but isn't one, or
    a tag stands where no value goes, naming its line: counted from `first_line`, the line the
    text starts on in `script`, when given."""
    misshapen = misshapen_tag_line(text)
    if misshapen is not None:
        raise ConversionRefused(
            f"{_line_named(script, first_line + misshapen - 1)} has text starting <PARM that "
            'isn\'t a Script tag as a Conversion reads one: <PARM="NAME"/>, NAME in double '
            'quotes, closed by "/>"')
    readable = readable_tags(text)
    with _without_sqlglots_warning():
        trees = read_hive(readable)
    for tree in trees:
        for identifier in tree.find_all(exp.Identifier):
            why = _why_a_tag_cant_stand_there(identifier)
            if why is not None:
                line_in_text = _hive_line(identifier, readable) or 1
                line = first_line + line_in_text - 1
                raise ConversionRefused(
                    f"{_line_named(script, line)} has {identifier.name} {why}: a Script tag "
                    "stands for a value only, such as a date or a number, and a Conversion "
                    "reads past one only where a value goes")
    return trees


@contextlib.contextmanager
def _without_sqlglots_warning() -> Iterator[None]:
    """While the block runs, sqlglot doesn't warn of a statement it keeps as a Command, such as
    SET hivevar:day=...: a Conversion reads that itself, or names it when it can't."""

    def is_shown(record: logging.LogRecord) -> bool:
        return "contains unsupported syntax" not in record.getMessage()

    logger = logging.getLogger("sqlglot")
    logger.addFilter(is_shown)
    try:
        yield
    finally:
        logger.removeFilter(is_shown)


def _line_named(script: str, line: int) -> str:
    """A line of the Hive, as a refusal names it: "daily.hql, line 4", or "line 4"."""
    return f"{script}, line {line}" if script else f"line {line}"


def _why_a_tag_cant_stand_there(identifier: exp.Identifier) -> str | None:
    """Why a name sqlglot read can't be a Script tag's place, when it is a tag: where a
    table's or a column's name goes, or where a whole condition goes; None when it can, or
    isn't a tag."""
    if tag_name(identifier.name) is None:
        return None
    column = identifier.parent
    if isinstance(column, exp.Table):
        return "where a table's name goes"
    if not isinstance(column, exp.Column) or column.this is not identifier or column.table:
        return "where a column's name goes"
    child, parent = column, column.parent
    while isinstance(parent, exp.Paren):
        child, parent = parent, parent.parent
    if isinstance(parent, (exp.Where, exp.Having, exp.Connector, exp.Not, exp.Join)):
        return "where a whole condition goes"
    if isinstance(parent, exp.If) and parent.this is child:
        return "where a whole condition goes"
    return None


def _the_one_query(text: str, result: ConvertedQuery, *, table_file: bool = False
                   ) -> exp.Expression:
    """The one statement in `text` that isn't a SET line, its SET lines kept as `result`'s
    Session settings; refused when sqlglot can't read it, or it holds more than one."""
    try:
        parsed = [one for one in _trees_of(text) if one is not None]
    except sqlglot.errors.ParseError as error:
        # sqlglot 30.19.0, the bottom of the range, can't read Hive's FROM ... INSERT ...
        # INSERT, which 30.23.0 reads as one MultitableInserts.
        targets = re.findall(r"\bINSERT\s+(?:OVERWRITE|INTO)\s+(?:TABLE\s+)?([\w.`]+)", text,
                             re.IGNORECASE)
        if re.match(r"\s*FROM\b", text, re.IGNORECASE) and len(targets) > 1:
            raise ConversionRefused(_SEVERAL_INSERTS.format(
                count=len(targets), targets=", ".join(targets))) from error
        raise ConversionRefused(f"sqlglot can't read it as Hive: {error}") from error
    queries = _keep_settings(parsed, text, result, table_file)
    if len(queries) != 1:
        raise ConversionRefused(f"it holds {len(queries)} statements, where one query "
                                "goes")
    return queries[0]


def _keep_settings(parsed: list[exp.Expression], text: str, result: ConvertedQuery,
                   table_file: bool) -> list[exp.Expression]:
    """Keep each SET value, including its tags, and return the other statements."""
    queries, sets = [], []
    for one in parsed:
        if isinstance(one, exp.Set):
            for item in one.expressions:
                assigned = item.this
                result.settings[sql_text(assigned.this)] = _setting_value(assigned.expression)
        elif isinstance(one, exp.Command) and str(one.this).upper() == "SET":
            # A SET line sqlglot can't look inside, such as SET hivevar:day=...
            name, _, value = str(one.expression).strip().partition("=")
            result.settings[name.strip()] = value.strip()
        else:
            queries.append(one)
            continue
        sets.append(one)
        if table_file and TAG.search(text):
            for tag in tags_in(tags_as_written(sql_text(one))):
                result.note_tag(tag.name, tag.quoted)
    if sets:
        result.findings.append(Finding(
            # A Command notes no line, so the first SET is found in the text.
            _hive_line(sets[0], text) or text.count("\n", 0, re.search(
                r"^[ \t]*SET\b", text, re.IGNORECASE | re.MULTILINE).start()) + 1, "settings",
            f"its {singular_or_plural(len(sets), 'SET line is', f'{len(sets)} SET lines are')} "
            "the Session settings HIVE_SETTINGS, which session_settings() gives"))
    return queries


def _setting_value(value: exp.Expression) -> str:
    """A SET line's value as text: true or false, a value's own text, or else its Hive."""
    if isinstance(value, exp.Boolean):
        return str(value.this).lower()
    if isinstance(value, exp.Literal):
        return value.this
    return sql_text(value)


def _query_with(query: exp.Expression, with_: exp.Expression | None) -> exp.Expression:
    """A copy of `query`, its WITH set to `with_`, or taken away when that is None."""
    query = query.copy()
    query.set("with_", with_.copy() if with_ is not None else None)
    return query


def convert_query(text: str, columns_of: Callable[[str], list[str] | None],
                  database: str = "default", *,
                  saved_table: str | None = None,
                  target: list[str] | None = None,
                  earlier: dict[str, ConvertedQuery] | None = None,
                  keep_because: str = "") -> ConvertedQuery:
    """Read one Hive query and give back the Python that builds it again.

    `columns_of` gives a table's columns, by "db.table", from its Table reference, or None when
    there is none; `database` is the one a table named without one is in. SET lines become the
    query's Session settings; an INSERT ... SELECT keeps its SELECT, and its PARTITION(...)
    columns are noted. A script of several queries is refused: a batch, which convert takes,
    reads it. With saved_table, the logic imports sources by their own files under tables/
    and a self-read uses the Saved table in the same file. Earlier tables in the same
    script may have named columns the query still reads as _c1. Given `keep_because`, why the
    Toolbox refused the Python, the whole query is kept as an Unchecked statement.
    """
    converter = _Converter(columns_of, database, text, saved_table)
    result = converter.result
    query = _the_one_query(text, result, table_file=saved_table is not None)
    for name in query.find_all(exp.Identifier):
        if tag_name(name.name) is None:  # a Script tag's NAME keeps its case
            name.set("this", name.name.lower())  # Hive reads a name whatever its case
    converter.leave_out_sort_arrays_true(query)
    # A WITH before INSERT ... SELECT is the INSERT's; before a SELECT, the SELECT's.
    with_ = query.args.get("with_")
    if isinstance(query, exp.MultitableInserts):
        targets = [sql_text(one.this) for one in query.expressions]
        raise ConversionRefused(_SEVERAL_INSERTS.format(count=len(targets),
                                                        targets=", ".join(targets)))
    insert = None
    if isinstance(query, exp.Insert):
        insert, query = query, _note_insert(query, result, text)
    if not isinstance(query, (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery)):
        raise ConversionRefused(f"it is a {type(query).__name__.upper()}, not a query")
    with_ = with_ or query.args.get("with_")
    whole = _query_with(query, with_)
    _note_what_it_reads(converter, whole, insert)
    _convert_clauses(converter, whole, target, earlier or {}, keep_because)
    if result.settings and saved_table is None:
        result.constants.insert(0, ("HIVE_SETTINGS", _settings_dict(result.settings)))
    return result


def _convert_clauses(converter: _Converter, whole: exp.Expression, target: list[str] | None,
                     earlier: dict[str, ConvertedQuery], keep_because: str) -> None:
    """Convert the query and its CTEs together, keeping the original if any part fails, or if
    `keep_because` says why it must stay Hive."""
    result = converter.result
    before = list(result.findings)
    query = whole
    if converter.saved_table:
        query = _add_column_decisions(whole, converter, target, earlier)
    decision_imports = list(result.table_imports)
    with_ = query.args.get("with_")
    query = _query_with(query, None)
    try:
        if keep_because:
            raise Unconvertible(keep_because)
        for cte in (with_.expressions if with_ else []):
            converter.add_cte(cte)
        if isinstance(query, exp.Select):
            result.clauses = converter.clauses(query)
            result.query = (f"{converter.use('statement')}(\n"
                            + "".join(f"    {_indented(clause, 4)},\n"
                                      for clause in result.clauses) + ")")
        else:
            result.query = converter.query(query)
    except Unconvertible as why:
        # What was converted before it stopped is no use to the Unchecked statement.
        result.clauses, result.assignments, result.constants = None, [], []
        result.names = set()
        # An INSERT still fills its table by place. Keep its output names and the
        # Decisions they read, even though no Python clauses could be built.
        result.table_imports = decision_imports
        result.findings = before + [Finding(_hive_line(whole, converter.text), "unchecked",
                                            f"the whole query stays an Unchecked statement, "
                                            f"unchecked_hive(...): {why}")]
        original = sql_text(whole)
        if converter.saved_table:
            original = tags_as_written(original)
        result.query = f"{converter.use('unchecked_hive')}({python_literal(original)})"
        result.kept_whole = True
        result.kept_because = str(why)


def unread_query(text: str, settings: str, why: str) -> ConvertedQuery:
    """An Unchecked statement for a query with no parse tree or known outputs, `why` what
    sqlglot found."""
    result = ConvertedQuery(names={"unchecked_hive"}, kept_whole=True, kept_because=why)
    if settings:
        _keep_settings(_trees_of(settings), settings, result, table_file=True)
    result.query = f"unchecked_hive({python_literal(text)})"
    for tag in tags_in(text):
        result.note_tag(tag.name, tag.quoted)
    return result


# --- A batch of scripts (Toolbox 8.0, ticket 13) ---------------------------------------------

# What each statement of a batch is, by what it does: what a Conversion makes of it follows.
CREATE_AS = "create as"  # CREATE TABLE or VIEW ... AS a query: a Saved table of its query
CREATE = "create"  # CREATE TABLE (columns): the Saved table's columns, types and Partitions
INSERT = "insert"  # INSERT OVERWRITE or INTO: a Saved table, its logic the query
SETTING = "setting"  # SET: the Session settings of the writes after it in its script
NOTHING = "nothing"  # DROP, TRUNCATE, ADD PARTITION, MSCK REPAIR: the Saved table does it
OTHER = "other"  # anything else, or what sqlglot can't read: an Unchecked statement
# The note of a statement sqlglot can't read, before what sqlglot found.
UNREAD = "sqlglot can't read it: "
# The note of a SELECT on its own that isn't its script's last statement.
SELECT_ALONE = "a SELECT on its own, before the script's end"
QUERY = "query"  # a query alone, or a Final query: a Saved table named for the batch or script
WRITES = (CREATE_AS, INSERT, QUERY)
# The kinds that make a table of the batch, and those that name one.
MAKES = (CREATE_AS, CREATE, INSERT, QUERY)
NAMES_A_TABLE = (CREATE_AS, CREATE, INSERT, NOTHING)
# The trees a query alone may be.
_QUERIES = (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery)
# The file formats a Table reference's stored_as= takes, as a CREATE's STORED AS names them.
_STORED_AS = ("ORC", "PARQUET")
# Why a statement the Saved table does itself becomes nothing, its note.
DROPPED = "nothing: the Saved table's create() makes it new"
# What _create_note says of a CREATE TEMPORARY TABLE ... AS.
TEMPORARY = "was a temporary table"
# What a folded staging table's statements become, and one it couldn't fold.
FOLDED = ("folded into {readers}: a Derived table there, never created, written, compared or "
          "promoted")
KEPT = ("kept a Saved table: a statement reading it can't take its query as a Derived table, "
        "such as one sqlglot couldn't read, or a query alone among other statements")
TRUNCATED = "nothing: the write after it replaces every row"
PARTITIONED = "nothing: write() adds each Partition it writes"


@dataclass(frozen=True)
class NewestVersion:
    """A write convert found keeps, for each Key, the row with the highest Version column, a
    Newest-version write (Toolbox 8.11, ticket 03): the Key's columns and the Version column,
    by the names its rows give them, and how its script did it, for the proposal's why."""

    key: list[str]
    version: str
    why: str


@dataclass
class BatchStatement:
    """One statement of a batch: the script it is in and its line there, its Hive as written,
    sqlglot's tree of it (None when sqlglot can't read it), its kind, the table it creates or
    writes, as db.table, the tables it reads, and a note, such as that it was a view."""

    script: str
    line: int
    text: str
    tree: exp.Expression | None
    kind: str
    table: str | None = None
    reads: list[str] = field(default_factory=list)
    note: str = ""
    # Each staging table's CREATE ... AS folded into it, whose query it now holds as a CTE.
    folded: list[BatchStatement] = field(default_factory=list)
    # Whether it is its script's Final query, a query after the statements that write what it
    # reads, which writes a table named as a query alone is (Toolbox 8.10, ticket 11).
    final_query: bool = False
    # The Newest-version write convert found its write to be, and made its query the new rows
    # alone (Toolbox 8.11, ticket 03); None for any other.
    newest: NewestVersion | None = None
    # For a shared FROM, text keeps the script and its line breaks. This INSERT alone
    # keeps the shared FROM and WITH for the target's .original.hql.
    single_insert: str | None = None
    # The columns its INSERT listed, in the order its tree now fills them: the names the table
    # it writes has. Its text keeps the list as written.
    listed_columns: list[str] = field(default_factory=list)
    # The table its INSERT fills, as DESCRIBE gives it, where no CREATE TABLE does.
    described: Description | None = None
    # Each value its INSERT names as one of the table's columns where its place fills another:
    # its UNION's branch, from 1, or 0 with no UNION, the name and the column it filled; and
    # the same of a later branch of any UNION, whose columns are those its first branch names.
    names_elsewhere: list[tuple[int, str, str]] = field(default_factory=list)
    names_in_unions: list[tuple[int, str, str]] = field(default_factory=list)
    # The table's columns, as DESCRIBE gives them, where its INSERT doesn't fit them, and why.
    misfit: list[str] = field(default_factory=list)
    why_it_misfits: str = ""
    # In a FROM with several INSERTs, how many lines below the FROM its own INSERT is.
    lines_below: int = 0

    def where(self) -> str:
        """Its script and its line there, such as "daily.hql line 3"."""
        return f"{self.script} line {self.line + self.lines_below}"


def split_statements(text: str) -> list[tuple[int, str]]:
    """Each statement of a script, with the line it starts on: the text between semicolons
    that aren't inside quotes or a -- comment, empty ones left out."""
    found = []
    start, quote, in_comment = 0, "", False
    for at, letter in enumerate(text):
        if in_comment:
            in_comment = letter != "\n"
        elif quote:
            if letter == quote:
                quote = ""
        elif letter in "'\"`":
            quote = letter
        elif text.startswith("--", at):
            in_comment = True
        elif letter == ";":
            found.append((start, text[start:at]))
            start = at + 1
    found.append((start, text[start:]))
    statements = []
    for begins, piece in found:
        if not _without_comments(piece).strip():
            continue
        skipped, kept = _from_its_first_line(piece)
        statements.append((text.count("\n", 0, begins) + skipped + 1, kept))
    return statements


def _from_its_first_line(piece: str) -> tuple[int, str]:
    """A statement's text from its first line that isn't blank or a comment, and how many
    lines came before that one."""
    lines = piece.split("\n")
    skipped = 0
    while not _without_comments(lines[skipped]).strip():
        skipped += 1
    return skipped, "\n".join(lines[skipped:]).strip()


def _without_comments(text: str) -> str:
    """Hive text with each -- comment taken out, to tell an empty statement."""
    return re.sub(r"--[^\n]*", "", text)


def batch_statements(scripts: list[tuple[str, str]], database: str,
                     query_table: str | None = None,
                     described: Callable[[str], Description | None] | None = None
                     ) -> list[BatchStatement]:
    """Each statement of each script, `scripts` as (its name, its text), in the order given:
    what it is, what it writes and what it reads. A table named without its database is in
    `database`. A query alone, the only statement but SET lines, writes `query_table`; of
    several scripts, a script
    that holds one query alone, but SET lines, writes the table named for the script,
    <database>.<its file's name>. A script's Final query, its last query when only SET lines
    and DROPs follow it, as of its Staging tables, writes a table named as a query alone is:
    `query_table` when the batch is that one script, else the one named for the script (Toolbox
    8.10). Any other query among other statements writes nothing, and is listed as Hive.
    `described` gives a table as DESCRIBE does, for an INSERT whose table no script creates."""
    statements = []
    for script, text in scripts:
        for line, piece in split_statements(text):
            statements += _read_statements(script, line, piece, database)
    _fill_tables_by_place(statements, described)
    queries = [each for each in statements if each.kind == QUERY]
    rest = [each for each in statements if each.kind not in (SETTING, QUERY)]
    alone = len(queries) == 1 and not rest and query_table is not None
    # Of several scripts, each query is named for its script.
    for_its_script = len(scripts) > 1
    for each in queries:
        each.table = None
        if alone:
            each.table = query_table
        elif for_its_script:
            each.table = _script_query_table(each, statements, database)
        if each.table is None and _ends_its_script(each, statements):
            if for_its_script:
                each.table = _named_for_its_script(each, database)
            else:
                each.table = query_table
            # Only a query that writes a table is a Final query: with no query_table given, a
            # batch of one script's is listed as Hive, as any other query is.
            each.final_query = each.table is not None
        if each.table is None:
            each.kind = OTHER
            each.note = SELECT_ALONE
        else:
            each.reads = _tables_it_reads(each.tree, None, database)
    return statements


def _fill_tables_by_place(statements: list[BatchStatement],
                          described: Callable[[str], Description | None] | None) -> None:
    """Have each INSERT name the table's column each value fills, in the table's own order,
    with no list, and each UNION name its branches' columns as its first does. Hive does both
    by place, and all that reads the statements after this goes by name."""
    inserts = [each for each in statements if each.kind == INSERT]
    for table in dict.fromkeys(each.table for each in inserts):
        own = [each for each in inserts if each.table == table]
        known = _table_created(statements, table)
        if known is None and described is not None:
            known = described(table)
            for each in own if known is not None else []:
                each.why_it_misfits = _why_it_misfits(each, known)
                if each.why_it_misfits:
                    each.misfit = list(known.columns)
            if any(each.misfit for each in own):
                known = None
            for each in own:
                each.described = known
        order = _columns_in_order(own, known)
        for each in own:
            _fill_by_place(each, known, order, is_alone=len(own) == 1)
    for each in statements:
        if each.kind in WRITES and each.tree is not None:
            _name_unions_by_place(each)


def _why_it_misfits(insert: BatchStatement, known: Description) -> str:
    """Why an INSERT doesn't give one value for each column of a table DESCRIBE gave, in words,
    or "" where it does or has a `*`, whose columns aren't known yet: the warehouse's table may
    be another by now."""
    filled = _columns_filled(insert, known)
    missing = [column for column in filled if column not in known.columns]
    if missing:
        return f"it fills {in_words(missing)}, which the table doesn't have"
    if _has_star(insert):
        return ""
    selects = _selects_stacked(insert.tree.expression)
    for branch, select in enumerate(selects, 1):
        if len(select.expressions) != len(filled):
            gives = f"branch {branch} of its UNION" if len(selects) > 1 else "its SELECT"
            return (f"{gives} gives {counted(len(select.expressions), 'value')}, and Hive "
                    f"needs {len(filled)}, for {in_words(filled)}")
    return ""


def _has_star(insert: BatchStatement) -> bool:
    """Whether an INSERT's query, or a branch of its UNION, gives a `*`."""
    items = []
    for select in _selects_stacked(insert.tree.expression):
        items += select.expressions
    return any(_is_star(item) for item in items)


def _table_created(statements: list[BatchStatement], table: str) -> Description | None:
    """A table's columns, as the statement that makes it gives them; None where none does, or
    a CREATE ... AS leaves one with no name."""
    for each in statements:
        if each.table == table and each.kind == CREATE:
            columns, partitions = created_columns(each)
            return Description(table, columns, partitioned_by=partitions)
        if each.table == table and each.kind == CREATE_AS:
            selects = _selects_stacked(each.tree.expression)
            names = _output_names(selects[0]) if selects else []
            if names and all(names) and "*" not in names:
                return Description(table, dict.fromkeys(names, ""))
            return None
    return None


def _columns_in_order(inserts: list[BatchStatement], known: Description | None) -> list[str]:
    """A table's columns in their order, partition columns last: as `known` gives them, or as
    its first INSERT lists them. [] where nothing is known and its INSERTs don't all list the
    same columns, so nothing says the order."""
    if known is not None:
        return list(known.columns)
    if not all(isinstance(each.tree.this, exp.Schema) for each in inserts):
        return []
    partitions = insert_partitions(inserts[0])
    listed = [_columns_listed(each) for each in inserts]
    first = [column for column in listed[0] if column not in partitions]
    if any(set(columns) - set(partitions) != set(first) for columns in listed):
        return []
    return first + partitions


def _columns_listed(insert: BatchStatement) -> list[str]:
    """The columns an INSERT lists after its table's name, none for one with no list."""
    if not isinstance(insert.tree.this, exp.Schema):
        return []
    return [one.name.lower() for one in insert.tree.this.expressions]


def _dynamic_partitions(insert: BatchStatement, known: Description | None) -> list[str]:
    """The partition columns an INSERT fills from its rows, in its PARTITION(...)'s order: every
    one of the table's where it has no PARTITION(...)."""
    named = insert_partitions(insert)
    if not named and known is not None:
        return known.partitioned_by
    fixed = static_partition(insert)
    return [column for column in named if column not in fixed]


def _columns_filled(insert: BatchStatement, known: Description | None) -> list[str]:
    """The table's column each column of an INSERT's SELECT fills, by place, as Hive fills
    them: the one rule of it, which all of a Conversion reads. It is the column the INSERT
    lists there, or the table's, as `known` gives it, or, with neither, the SELECT's own name
    for it, "" for none; and the last ones are the dynamic partition columns."""
    dynamic = _dynamic_partitions(insert, known)
    listed = _columns_listed(insert)
    if listed:
        return listed + [column for column in dynamic if column not in listed]
    if known is not None:
        return [column for column in known.columns
                if column not in known.partitioned_by] + dynamic
    selects = _selects_stacked(insert.tree.expression)
    names = _output_names(selects[0]) if selects else []
    if len(names) < len(dynamic):
        return []
    taken = set(insert_partitions(insert))
    filled = []
    for name in names[:len(names) - len(dynamic)]:
        unique, number = name, 1
        while name and unique in taken:
            # The table can't have two columns of one name, so this one was named otherwise.
            number += 1
            unique = f"{name}_{number}"
        taken.add(unique)
        filled.append(unique)
    return filled + dynamic


def _fill_by_place(insert: BatchStatement, known: Description | None, order: list[str], *,
                   is_alone: bool) -> None:
    """Have one INSERT's query name the column of the table each value fills, in the table's
    `order`, with no list, and NULL for a column its list leaves out. One whose query doesn't
    give a value for each is left as it is written. `is_alone` says it is the one INSERT of its
    table, whose columns with no name are Decisions."""
    filled = _columns_filled(insert, known)
    if known is not None and known.partitioned_by and not insert_partitions(insert):
        # Hive fills every partition column from the rows, as PARTITION (dt) has it.
        _target(insert.tree).set("partition", exp.Partition(
            expressions=[exp.column(name_in_hive(name)) for name in known.partitioned_by]))
    tree = insert.tree.copy()
    if not _gives_one_each(tree.expression, filled):
        return
    listed = _columns_listed(insert)
    fixed = static_partition(insert)
    columns = [column for column in order if column not in fixed]
    if listed and not set(filled) <= set(columns):
        return
    names = filled
    selects = _selects_stacked(tree.expression)
    if known is not None and not listed and is_alone and len(selects) == 1:
        names = [name if was and not UNNAMED_NAME.fullmatch(was) else ""
                 for name, was in zip(filled, _output_names(selects[0]), strict=True)]
    table_columns = {*filled, *order, *(known.columns if known is not None else [])}
    insert.names_elsewhere = []
    for branch, select in enumerate(selects, 1 if len(selects) > 1 else 0):
        insert.names_elsewhere += _names_elsewhere(select, filled, table_columns, branch)
    _name_a_statements_query(insert, tree.expression, names, always=bool(listed))
    if listed:
        _have_numbers_follow(tree.expression, {
            place: columns.index(column) + 1 for place, column in enumerate(filled, 1)})
        for select in selects:
            by_name = dict(zip(filled, select.expressions, strict=True))
            select.set("expressions", [
                by_name.get(column) or exp.alias_(exp.Null(), name_in_hive(column))
                for column in columns])
        tree.set("this", tree.this.this)
        insert.listed_columns = columns
    insert.tree = tree


def _name_a_statements_query(statement: BatchStatement, query: exp.Expression,
                             names: list[str], *, always: bool = False) -> None:
    """Name the columns of a query of a statement's by place, a refusal naming its line in the
    script."""
    try:
        _name_by_place(query, names, statement.text, always=always)
    except ConversionRefused as why:
        where = statement.where()
        if why.line is not None:
            where = f"{statement.script} line {statement.line + why.line - 1}"
        raise ConversionRefused(f"{where}: {why}") from why


def _names_elsewhere(select: exp.Select, filled: list[str], table_columns: set[str],
                     branch: int) -> list[tuple[int, str, str]]:
    """Each value of a SELECT named as one of `table_columns` where its place fills another,
    with its UNION's `branch` and that column: likely a fault in the script, which convert
    says. A value of any other name, as most of a source's are, says nothing of its place."""
    found = []
    for name, column in zip(_output_names(select), filled, strict=True):
        if name in table_columns and column and name != column:
            found.append((branch, name, column))
    return found


def _name_unions_by_place(statement: BatchStatement) -> None:
    """Have each branch of each UNION, INTERSECT or EXCEPT of a statement, its CTEs' and
    subqueries' too, name its columns as the first branch does, as Hive joins them by place,
    and keep each name that differed, for convert to say."""
    for union in list(statement.tree.find_all(exp.SetOperation)):
        first, *others = _selects_stacked(union)
        names = _output_names(first)
        for branch, select in enumerate(others, 2):
            if _output_names(select) != names and _gives_one_each(select, names):
                for move in _names_elsewhere(select, names, set(names) - {""}, branch):
                    if move not in statement.names_in_unions:
                        statement.names_in_unions.append(move)
                _name_a_statements_query(statement, select, names)


def write_stars_by_place(pieces: list[BatchStatement], known: Description | None,
                          types: dict[str, dict[str, str]]) -> None:
    """Write a `*` out where the columns it stands for, by `types`, each table's columns by its
    name, aren't named as their places need: the table's, `known`, that an INSERT fills, or
    those of the first branch of a UNION. Then name them so."""
    for piece in pieces:
        written_out = _selects_written_out(piece, types)
        if not written_out:
            continue
        for union in piece.tree.find_all(exp.SetOperation):
            _write_stars_out(_selects_stacked(union), written_out, None)
        _name_unions_by_place(piece)
        if piece.kind == INSERT and known is not None and _has_star(piece):
            filled = _columns_filled(piece, known)
            _write_stars_out(_selects_stacked(piece.tree.expression), written_out, filled)
            _fill_by_place(piece, known, list(known.columns), is_alone=len(pieces) == 1)


def _selects_written_out(piece: BatchStatement, types: dict[str, dict[str, str]]
                         ) -> dict[int, exp.Select]:
    """Each SELECT of a write that has a `*`, by its id, as sqlglot writes it out from `types`;
    none where it can't."""
    with_stars = {}
    for select in list(piece.tree.find_all(exp.Select)):
        if any(_is_star(item) for item in select.expressions):
            number = str(len(with_stars))
            with_stars[number] = select
            select.meta["with_star"] = number
    typed = _typed_query(piece, types) if with_stars else None
    written_out = {}
    for select in typed.find_all(exp.Select) if typed is not None else []:
        number = select.meta.get("with_star")
        if number is not None and not any(_is_star(item) for item in select.expressions):
            written_out[id(with_stars[number])] = select
    for select in with_stars.values():
        del select.meta["with_star"]
    return written_out


def _write_stars_out(selects: list[exp.Select], written_out: dict[int, exp.Select],
                     filled: list[str] | None) -> None:
    """Write the `*` of each SELECT out where one of them doesn't name its columns as `filled`,
    or, with None, as the first of them does."""
    shown = [written_out.get(id(select), select) for select in selects]
    names = filled or _output_names(shown[0])
    if not all(_gives_one_each(each, names) for each in shown):
        return
    if all(_output_names(each) == names for each in shown):
        return
    for select, each in zip(selects, shown, strict=True):
        if each is not select:
            select.set("expressions", [item.copy() for item in each.expressions])


def _script_query_table(query: BatchStatement, statements: list[BatchStatement],
                        database: str) -> str | None:
    """The table a query writes when its script holds it alone, SET lines aside: named for
    the script, its file's name in lowercase with _ for each other character; None when the
    script holds more."""
    own = [each for each in statements if each.script == query.script and each.kind != SETTING]
    if len(own) != 1 or own[0] is not query:
        return None
    return _named_for_its_script(query, database)


def _named_for_its_script(query: BatchStatement, database: str) -> str:
    """The table a query named for its script writes, <database>.<its file's name>, in
    lowercase with _ for each other character."""
    stem = re.sub(r"[^a-z0-9_]", "_", query.script.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower())
    return f"{database}.{stem}"


def _ends_its_script(query: BatchStatement, statements: list[BatchStatement]) -> bool:
    """Whether a query ends its script, which makes it its script's Final query (Toolbox 8.10,
    ticket 11): the last statement of its script but SET lines and DROPs, which a script ends
    with to take out its Staging tables."""
    own = [each for each in statements if each.script == query.script
           and each.kind != SETTING and not isinstance(each.tree, exp.Drop)]
    return own[-1] is query


def _read_statements(script: str, line: int, text: str,
                     database: str) -> list[BatchStatement]:
    """One statement as a batch reads it: a FROM with several INSERTs as a write per target,
    each reading the shared FROM; any other as itself."""
    statement = _read_statement(script, line, text, database)
    if not isinstance(statement.tree, exp.MultitableInserts):
        return [statement]
    source = statement.tree.args["source"]
    writes = []
    for each in statement.tree.expressions:
        insert = each.copy()
        if not isinstance(insert.expression, exp.Select):
            raise ConversionRefused("each INSERT after a shared FROM needs a SELECT")
        insert.expression.from_(source.copy(), copy=False)
        if statement.tree.args.get("with_") is not None:
            insert.set("with_", statement.tree.args["with_"].copy())
        write = BatchStatement(script, line, text, insert, INSERT,
                               note="was one target of a FROM with several INSERTs",
                               single_insert=tags_as_written(sql_text(insert)),
                               lines_below=(_hive_line(_target(insert), text) or 1) - 1)
        write.table = _full_name(_target(insert), database)
        write.reads = _tables_it_reads(insert, write.table, database)
        writes.append(write)
    return writes


def _read_statement(script: str, line: int, text: str, database: str) -> BatchStatement:
    """One statement, read by sqlglot where it can be, and sorted by what it does."""
    unread = ""
    try:
        trees = _trees_of(text, script, line)
    except sqlglot.errors.ParseError as error:
        trees = []
        # sqlglot's first line, its class path cut to the class: "Required keyword: 'this'
        # missing for And. Line 2, Col: 51."
        found = re.sub(r"<class '[\w.]*\.(\w+)'>", r"\1", str(error).splitlines()[0])
        unread = UNREAD + found.rstrip(".")
    if len(trees) != 1:
        return BatchStatement(script, line, text, None, OTHER, note=unread)
    tree = trees[0]
    statement = BatchStatement(script, line, text, tree, _kind(tree))
    if statement.kind in NAMES_A_TABLE:
        statement.table = _full_name(_target(tree), database)
    if statement.kind in WRITES:
        statement.reads = _tables_it_reads(tree, statement.table, database)
    if statement.kind == CREATE_AS:
        statement.note = _create_note(tree)
    if statement.kind == NOTHING:
        statement.note = _why_nothing(tree)
    return statement


def _counted_where(counted: exp.Expression) -> exp.Expression | None:
    """The condition c of COUNT(CASE WHEN c THEN 1 END), a count of the rows where c holds, as
    count_rows(where=c) writes it: a CASE of one WHEN giving a value that isn't NULL, and no
    ELSE but NULL; None for any other COUNT."""
    if not isinstance(counted, exp.Case) or counted.this is not None:
        return None
    branches = counted.args.get("ifs")
    default = counted.args.get("default")
    if not branches or len(branches) != 1:
        return None
    if default is not None and not isinstance(default, exp.Null):
        return None
    given = branches[0].args["true"]
    if not isinstance(given, exp.Literal):
        return None
    return branches[0].this


def _kind(tree: exp.Expression) -> str:
    """What a statement does, as one of the kinds above."""
    if isinstance(tree, exp.Set) or _is_command(tree, "SET"):
        return SETTING
    if isinstance(tree, exp.Create) and tree.args.get("kind") in ("TABLE", "VIEW"):
        return _create_kind(tree)
    if isinstance(tree, exp.Insert) and isinstance(_target(tree), exp.Table):
        return INSERT
    if isinstance(tree, _QUERIES):
        return QUERY
    if _is_one_a_saved_table_does(tree):
        return NOTHING
    return OTHER


def _is_command(tree: exp.Expression, word: str) -> bool:
    """Whether sqlglot read a statement as a Command starting with `word`, as it reads a SET
    line it can't look inside, or MSCK REPAIR."""
    return isinstance(tree, exp.Command) and str(tree.this).upper().split()[:1] == [word]


def _create_kind(tree: exp.Expression) -> str:
    """A CREATE TABLE or VIEW's kind: a CREATE ... AS, a CREATE of its columns, or another."""
    if tree.expression is not None:
        return CREATE_AS
    if isinstance(tree.this, exp.Schema):
        return CREATE
    return OTHER


def _why_nothing(tree: exp.Expression) -> str:
    """Why a statement a Saved table does itself becomes nothing, as batch.md says it."""
    if isinstance(tree, exp.Drop):
        return DROPPED
    if isinstance(tree, exp.TruncateTable):
        return TRUNCATED
    return PARTITIONED


def _is_one_a_saved_table_does(tree: exp.Expression) -> bool:
    """Whether a statement is one a Saved table does itself: a DROP or TRUNCATE of a table, an
    ADD PARTITION, or MSCK REPAIR."""
    if isinstance(tree, (exp.Drop, exp.TruncateTable)):
        return isinstance(_target(tree), exp.Table)
    if isinstance(tree, exp.Alter):
        return "ADD PARTITION" in sql_text(tree).upper()
    return _is_command(tree, "MSCK")


def _target(tree: exp.Expression) -> exp.Expression | None:
    """The table a statement creates, writes, drops or empties."""
    target = tree.this
    # A TRUNCATE lists its tables, and so does a DROP from sqlglot 30.23.0 on.
    listed = tree.args.get("tables")
    if isinstance(tree, exp.TruncateTable):
        listed = tree.expressions
    if target is None and listed:
        target = listed[0]
    if isinstance(target, exp.Schema):
        target = target.this
    return target


def _full_name(table: exp.Expression | None, database: str) -> str | None:
    """A table's name as db.table, in small letters, as Hive keeps it; `database` when it is
    named without one."""
    if not isinstance(table, exp.Table):
        return None
    return f"{(table.db or database).lower()}.{table.name.lower()}"


def _tables_it_reads(tree: exp.Expression, written: str | None, database: str) -> list[str]:
    """Each table a statement reads, once, in order: every table it names but the one it
    writes and its CTEs."""
    derived = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    read = []
    for table in tree.find_all(exp.Table):
        if not table.db and table.name.lower() in derived:
            continue
        name = _full_name(table, database)
        if name != written:
            read.append(name)
    return list(dict.fromkeys(read))


def _create_note(tree: exp.Expression) -> str:
    """What the checklist says of a CREATE ... AS: that it was a view, or a temporary table."""
    if tree.args.get("kind") == "VIEW":
        return "was a view"
    properties = tree.args.get("properties")
    if properties is not None and any(isinstance(each, exp.TemporaryProperty)
                                      for each in properties.expressions):
        return TEMPORARY
    return ""


def dev_names(statements: list[BatchStatement], dev: str,
              rename: dict[str, str]) -> dict[str, str]:
    """Each table the batch creates or writes, by its name, and its name in the Dev Database:
    <table>_<its database>, or the name `rename` gives it. Two tables with one name in dev are
    refused, naming both."""
    names: dict[str, str] = {}
    taken: dict[str, str] = {}
    for statement in statements:
        table = statement.table
        if statement.kind not in MAKES or table in names:
            continue
        database, short = split_table_name(table)
        if statement.kind == QUERY:
            # A query alone is named for the batch, or its script, which name no database.
            name = f"{dev}.{rename.get(table, short)}"
        else:
            name = f"{dev}.{rename.get(table, f'{short}_{database}')}"
        if name in taken:
            raise ConversionRefused(
                f"{taken[name]} and {table} are both {name} in the Dev Database: rename one "
                f'with rename={{"{table}": "<another name>"}}')
        taken[name] = table
        names[table] = name
    return names


def query_named_like_another(statements: list[BatchStatement]) -> BatchStatement | None:
    """The first query alone whose table, named for its file or the batch, is one the batch
    reads or another statement names, whose place its write would take; None when there is
    none."""
    tables_read: set[str] = set()
    for each in statements:
        tables_read.update(each.reads)
    for statement in statements:
        if statement.kind != QUERY:
            continue
        named_by_others = {each.table for each in statements if each is not statement}
        if statement.table in named_by_others | tables_read:
            return statement
    return None


def in_batch_order(statements: list[BatchStatement]) -> list[BatchStatement]:
    """The statements, each after every one that writes a table it reads, and otherwise in the
    order given; a statement that isn't a write stays after the one before it in its script. Two
    tables that read each other are refused, naming each."""
    _give_each_create_its_reads(statements)
    after = _what_each_follows(statements)
    ordered: list[int] = []
    while len(ordered) < len(statements):
        ready = [number for number in range(len(statements))
                 if number not in ordered and after[number] <= set(ordered)]
        if not ready:
            left = sorted({statements[number].table for number in range(len(statements))
                           if number not in ordered and statements[number].table})
            raise ConversionRefused(f"{in_words(left)} each read the other, so neither "
                                    "can be written first")
        ordered.append(ready[0])
    return [statements[number] for number in ordered]


def _give_each_create_its_reads(statements: list[BatchStatement]) -> None:
    """Give a CREATE of a table's columns what that table's writes read, so it comes just
    before the first of them."""
    for statement in statements:
        if statement.kind == CREATE:
            statement.reads = []
            for each in statements:
                if each.kind in WRITES and each.table == statement.table:
                    statement.reads += each.reads


def _what_each_follows(statements: list[BatchStatement]) -> list[set[int]]:
    """For each statement, by its place, the places of the statements it comes after: each
    other one that writes a table it reads, and, for one that isn't a write, the statement
    before it in its script."""
    writers: dict[str, list[int]] = {}
    for number, statement in enumerate(statements):
        if statement.kind in WRITES:
            writers.setdefault(statement.table, []).append(number)
    after: list[set[int]] = []
    for number, statement in enumerate(statements):
        needs = set()
        for table in statement.reads:
            for writer in writers.get(table, []):
                if not _is_later_in_its_script(statements, writer, number):
                    needs.add(writer)
        needs.discard(number)
        follows_its_script = (number > 0
                              and statements[number - 1].script == statement.script)
        if statement.kind not in WRITES and follows_its_script:
            needs.add(number - 1)
        after.append(needs)
    return after


def _is_later_in_its_script(statements: list[BatchStatement], writer: int,
                            reader: int) -> bool:
    """Whether a write comes after a read of its table in the same script: the read is of
    the table as it was, so the write needn't come first."""
    return writer > reader and statements[writer].script == statements[reader].script


def tables_read_as_they_were(ordered: list[BatchStatement],
                             names: dict[str, str]) -> list[str]:
    """Each table the batch reads as it was, not its own copy in dev, by its name, once."""
    read = []
    for each in ordered:
        if each.kind == CREATE:
            continue  # It reads nothing itself: each table its writes read is read there.
        in_dev = names_by_then(ordered, each, names)
        read += [table for table in each.reads if table not in in_dev]
    return list(dict.fromkeys(read))


def tables_in_order(ordered: list[BatchStatement]) -> list[str]:
    """Each table the batch makes, once, in the order of its first statement, but after each
    table its writes read that a statement before them makes: a CREATE of its columns may stand
    above those."""
    first_made: dict[str, int] = {}
    for number, statement in enumerate(ordered):
        if statement.kind in MAKES:
            first_made.setdefault(statement.table, number)
    placed: list[str] = []

    def place(table: str, waiting: tuple[str, ...]) -> None:
        if table in placed or table in waiting:
            return
        own_writes = {id(each) for each in writes_to(without_next_run_writes(ordered, table),
                                                     table)}
        for number, each in enumerate(ordered):
            if id(each) not in own_writes:
                continue
            for read in each.reads:
                if first_made.get(read, number) < number:
                    place(read, (*waiting, table))
        placed.append(table)

    for table in first_made:
        place(table, ())
    return placed


def writes_left_out(ordered: list[BatchStatement], table: str, database: str
                    ) -> tuple[list[BatchStatement], list[BatchStatement]]:
    """The writes of `table` its Saved table's logic leaves out: those that only leave the
    state the next run reads, and those a later INSERT OVERWRITE replaces."""
    kept = writes_to(without_next_run_writes(ordered, table), table)
    kept_ids = {id(each) for each in kept}
    pieces = {id(each) for each in pieces_of(ordered, table, database)}
    next_run = [each for each in writes_to(ordered, table) if id(each) not in kept_ids]
    return next_run, [each for each in kept if id(each) not in pieces]


def truncate_write_skips(ordered: list[BatchStatement], pieces: list[BatchStatement]
                         ) -> BatchStatement | None:
    """The TRUNCATE of a whole table before its writes, `pieces`, where the one write of them
    replaces only the Partitions it fills; None where there is none, or it replaces it all."""
    first = pieces[0]
    if not insert_partitions(first):
        return None
    for each in ordered[:ordered.index(first)]:
        if (each.table == first.table and each.note == TRUNCATED
                and _truncated_partition(each, ordered) is None):
            return each
    return None


def writes_to(ordered: list[BatchStatement],
              table: str) -> list[BatchStatement]:
    """Each statement of a batch that writes `table`, in the order they run."""
    return [each for each in ordered if each.kind in WRITES and each.table == table]


def create_of(ordered: list[BatchStatement],
              table: str) -> BatchStatement | None:
    """The CREATE of a table's columns a batch holds, if it holds one."""
    for each in ordered:
        if each.kind == CREATE and each.table == table:
            return each
    return None


def pieces_of(ordered: list[BatchStatement], table: str,
              database: str) -> list[BatchStatement]:
    """The writes to one table its Saved table's write stacks, in script order: each but those
    a later one, or a TRUNCATE before it, replaces whole. Refused, naming both writes, where
    one write isn't sure to give the rows of them all, or to keep the days they keep."""
    return _pieces_and_mode(ordered, table, database)[0]


def _pieces_and_mode(ordered: list[BatchStatement], table: str, database: str
                     ) -> tuple[list[BatchStatement], bool]:
    """The writes pieces_of gives, and whether the one write of them replaces what each
    Partition it fills held, or adds to it."""
    pieces: list[BatchStatement] = []
    # Each Partition replaced so far, or None for those an overwrite's rows chose, and whether
    # the whole table was.
    replaced: list[dict[str, str] | None] = []
    is_emptied = False
    appended: list[BatchStatement] = []
    for each in without_next_run_writes(ordered, table):
        if each.table != table:
            continue
        if each.kind == NOTHING and each.note == TRUNCATED:
            emptied = _truncated_partition(each, ordered)
            replaced.append(emptied)
            if emptied is None:
                pieces, appended, is_emptied = [], [], True
        if each.kind not in WRITES:
            continue
        _check_reads_no_piece(each, pieces, ordered, database)
        partition = _partition_written(each, ordered)
        if is_overwrite(each):
            pieces = [piece for piece in pieces if not _is_replaced(piece, each, ordered)]
            appended = [piece for piece in appended if _is_among(piece, pieces)]
            replaced.append(partition)
            is_emptied = is_emptied or each.kind != INSERT
        elif not is_emptied and not any(_is_same_partition(partition, one) for one in replaced):
            appended.append(each)
        pieces.append(each)
    added_to = [piece for piece in pieces if not _is_among(piece, appended)]
    if appended and added_to:
        _refuse_to_replace_and_add(added_to[0], appended[0], ordered)
    return pieces, not appended


def _is_replaced(earlier: BatchStatement, later: BatchStatement,
                 ordered: list[BatchStatement]) -> bool:
    """Whether a later overwrite replaces every row of an earlier write. Refused where their
    text can't tell, as two that fill their Partitions from their rows."""
    if later.kind != INSERT:
        return True
    first, second = _partition_written(earlier, ordered), _partition_written(later, ordered)
    if _is_same_partition(first, second):
        return True
    if first is None or second is None or not _are_sure_to_differ(first, second):
        _refuse_to_stack(
            earlier, later, f"{later.where()} may replace rows {earlier.where()} writes, and "
            "the script doesn't show whether it does", _join_or_take_out(earlier, later))
    return False


def _check_reads_no_piece(later: BatchStatement, pieces: list[BatchStatement],
                          ordered: list[BatchStatement], database: str) -> None:
    """Refuse a write that may read what one of the `pieces` before it wrote: one write of them
    all reads the table as it was before any."""
    if later.tree is None:
        return
    for piece in pieces:
        if _may_read_its_rows(later, piece, ordered, database):
            _refuse_to_stack(
                piece, later, f"{later.where()} may read the rows {piece.where()} writes, and "
                "one Statement reads the table as it was before",
                _read_its_query(piece, later, ordered))


def _may_read_its_rows(later: BatchStatement, earlier: BatchStatement,
                       ordered: list[BatchStatement], database: str) -> bool:
    """Whether a later write may read rows an earlier one writes: it reads their table, and
    its text doesn't pick another Partition there than the earlier one's."""
    written = _partition_written(earlier, ordered)
    return any(written is None
               or not _are_sure_to_differ(written, _partition_read(read, later, ordered))
               for read in _reads_of_its_own(later, database))


def _partition_read(read: exp.Table, statement: BatchStatement,
                    ordered: list[BatchStatement]) -> dict[str, str]:
    """The value each column of a table read is held to, SET values filled in, by a
    `dt = '2026-09-24'` in its SELECT's WHERE or its own JOIN's ON. A calculation is left out,
    as its text doesn't tell its value."""
    clauses = [read.find_ancestor(exp.Select).args.get("where")]
    join = read.parent
    if isinstance(join, exp.Join) and join.side not in ("RIGHT", "FULL"):
        clauses.append(join.args.get("on"))
    values = {}
    for clause in clauses:
        condition = clause.this if isinstance(clause, exp.Where) else clause
        for each in condition.flatten() if isinstance(condition, exp.And) else [condition]:
            if not isinstance(each, exp.EQ):
                continue
            column, value = each.this, each.expression
            if isinstance(column, exp.Literal):
                column, value = value, column
            if (isinstance(column, exp.Column) and isinstance(value, exp.Literal)
                    and column.table.lower() in ("", read.alias_or_name.lower())):
                values[column.name.lower()] = sql_text(value)
    return _with_set_values(values, statement, ordered)


def _refuse_to_stack(earlier: BatchStatement, later: BatchStatement, why: str,
                     fix: str) -> NoReturn:
    """Refuse two writes of one table no one write is sure to match, with the way out, `fix`."""
    raise ConversionRefused(
        f"A table's write() is one Statement. {why}",
        what=f"can't turn the writes of {earlier.table} at {earlier.where()} and "
             f"{later.where()} into one",
        fix=f"In a copy of the script, {fix}. Then convert the copy")


def _refuse_to_replace_and_add(replacing: BatchStatement, adding: BatchStatement,
                               ordered: list[BatchStatement]) -> NoReturn:
    """Refuse a write that replaces what its Partitions held beside one that adds to its own."""
    replaces = "replaces what the Partitions it fills held"
    if not is_overwrite(replacing):
        replaces = "fills a Partition a TRUNCATE empties first"
    earlier, later = replacing, adding
    if _is_among(adding, ordered[:ordered.index(replacing)]):
        earlier, later = adding, replacing
    _refuse_to_stack(
        earlier, later, f"{replacing.where()} {replaces}, and {adding.where()} adds to what "
        "its own held. One Statement can't do both",
        _replace_or_add(replacing, adding, ordered))


def _replace_or_add(replacing: BatchStatement, adding: BatchStatement,
                    ordered: list[BatchStatement]) -> str:
    """The user's choice where one of two writes replaces rows and the other adds them."""
    replace, add = "make both INSERT OVERWRITE", "make both INSERT INTO"
    first, second = _partition_written(replacing, ordered), _partition_written(adding, ordered)
    if first is None or second is None or not _are_sure_to_differ(first, second):
        joined = _joined(replacing, adding)
        replace = f"join them in one INSERT OVERWRITE with UNION ALL{joined}"
    if not is_overwrite(replacing):
        add = "take out the TRUNCATE"
    return (f"if each run should replace the Partitions the two fill, {replace}. If each run "
            f"should add rows, {add}")


def _join_or_take_out(earlier: BatchStatement, later: BatchStatement) -> str:
    """The ways out of two writes where the later may replace the earlier's rows."""
    joined = f"join them in one INSERT with UNION ALL{_joined(earlier, later)}"
    first = f"if the two fill different Partitions, {joined}"
    if not is_overwrite(earlier):
        # Joined, both replace: an INSERT INTO's rows no longer add to its Partition's.
        first = (f"if the two fill different Partitions and each run should replace them, "
                 f"{joined}. If each run should add rows, make both INSERT INTO")
    return (f"{first}. If {later.where()} replaces every row {earlier.where()} writes, take "
            f"out the write at {earlier.where()}")


def _read_its_query(earlier: BatchStatement, later: BatchStatement,
                    ordered: list[BatchStatement]) -> str:
    """The way out where a later write reads the rows of an earlier one, then what is left to do
    where no one write would match the two even so."""
    query = f"(SELECT {_selected_with_partitions(earlier)} FROM ...)"
    read = (f"put the SELECT at {earlier.where()}, in brackets, where {later.where()} reads "
            f"{later.table}, as in FROM {query} m, its columns named as the table's. That fits "
            "only if it reads no other rows of the table")
    first, second = _partition_written(earlier, ordered), _partition_written(later, ordered)
    if _is_same_partition(first, second) or not (is_overwrite(earlier) or is_overwrite(later)):
        return read
    if is_overwrite(earlier) and not is_overwrite(later):
        return f"{read}. Then, {_replace_or_add(earlier, later, ordered)}"
    if is_overwrite(later) and not is_overwrite(earlier):
        return f"{read}. Then, {_replace_or_add(later, earlier, ordered)}"
    if first is not None and second is not None and _are_sure_to_differ(first, second):
        return read
    return f"{read}. Then, {_join_or_take_out(earlier, later)}"


def _joined(earlier: BatchStatement, later: BatchStatement) -> str:
    """How to join two INSERTs of one table in one INSERT OVERWRITE with UNION ALL, by their own
    Partitions: each partition column named with no value, and last in each SELECT."""
    partitions = _partitions_of_both(earlier, later)
    if not partitions:
        return ""
    selects = [f"SELECT {_selected_with_partitions(each, partitions)} FROM ..."
               for each in (earlier, later)]
    return (f", such as INSERT OVERWRITE TABLE {earlier.table} "
            f"PARTITION ({', '.join(partitions)}) {' UNION ALL '.join(selects)}, "
            f"with {in_words(partitions)} last in each SELECT")


def _partitions_of_both(earlier: BatchStatement, later: BatchStatement) -> list[str]:
    return list(dict.fromkeys([*insert_partitions(earlier), *insert_partitions(later)]))


def _selected_with_partitions(write: BatchStatement,
                              partitions: list[str] | None = None) -> str:
    """What a write's SELECT gives, its own columns as "...", then each partition column: its
    fixed value, or its name where the rows give it."""
    fixed = static_partition(write)
    selected = ["..."]
    for column in partitions or insert_partitions(write):
        selected.append(f"{fixed[column]} AS {column}" if column in fixed else column)
    return ", ".join(selected)


def _partition_written(write: BatchStatement, ordered: list[BatchStatement]
                       ) -> dict[str, str] | None:
    """The value of each partition column a write fills, its SET values filled in: {} for a
    table with none, and None where its rows choose any."""
    values = static_partition(write)
    if set(insert_partitions(write)) != set(values):
        return None
    return _with_set_values(values, write, ordered)


def _truncated_partition(truncate: BatchStatement, ordered: list[BatchStatement]
                         ) -> dict[str, str] | None:
    """The Partition a TRUNCATE empties, or None for the whole table."""
    partition = truncate.tree.args.get("partition")
    if partition is None:
        return None
    values = {part.this.name.lower(): sql_text(part.expression)
              for part in partition.expressions if isinstance(part, exp.EQ)}
    return _with_set_values(values, truncate, ordered)


def _with_set_values(values: dict[str, str], statement: BatchStatement,
                     ordered: list[BatchStatement]) -> dict[str, str]:
    """Each value with what the SET lines before its statement give, and no quotes: Hive reads
    20260924 and '20260924' as one Partition."""
    given = _set_values(statement, ordered)
    return {column: _filled_in(value, given).strip("'\"") for column, value in values.items()}


# A SET line's name and value, and a variable where Hive fills one in.
_SET_LINE = re.compile(r"\s*SET\s+(?:hivevar:|hiveconf:)?([\w.]+)\s*=\s*(.*?)\s*\Z",
                       re.IGNORECASE | re.DOTALL)
_VARIABLE = re.compile(r"\$\{(?:hivevar:|hiveconf:)?([\w.]+)\}")


def _set_values(statement: BatchStatement, ordered: list[BatchStatement]) -> dict[str, str]:
    """The value each SET line before a statement, in its script, gives, by its name."""
    given: dict[str, str] = {}
    for each in _earlier_in_script(ordered, statement):
        found = _SET_LINE.match(each.text) if each.kind == SETTING else None
        if found is not None:
            given[found[1]] = _filled_in(found[2], given)
    return given


def _filled_in(text: str, given: dict[str, str]) -> str:
    """Hive text with each variable `given` holds written as its value."""

    def value(found: re.Match[str]) -> str:
        return given.get(found[1], found[0])

    return _VARIABLE.sub(value, text)


def _is_same_partition(first: dict[str, str] | None, second: dict[str, str] | None) -> bool:
    return first is not None and first == second


def _are_sure_to_differ(first: dict[str, str], second: dict[str, str]) -> bool:
    """Whether two Partitions differ in a column both give, whatever a variable or a Script tag
    left in them gives."""
    for column in first.keys() & second.keys():
        value, other = first[column], second[column]
        is_open = _VARIABLE.search(value + other) or tag_name(value) or tag_name(other)
        if value != other and not is_open and not TAG.search(value + other):
            return True
    return False


def without_next_run_writes(ordered: list[BatchStatement],
                            table: str) -> list[BatchStatement]:
    """The batch's statements, in the order they run, but each write of `table` that only
    leaves the state the next run reads, which its logic leaves out (Toolbox 8.11, ticket
    02)."""
    next_run_writes = {id(each)
                       for each in writes_after_their_readers(ordered, table)}
    return [each for each in ordered if id(each) not in next_run_writes]


def _earlier_in_script(ordered: list[BatchStatement],
                       first: BatchStatement) -> list[BatchStatement]:
    """The statements before the first write in the same script."""
    return [each for each in ordered[:ordered.index(first)] if each.script == first.script]


def settings_before(first: BatchStatement,
                    ordered: list[BatchStatement]) -> str:
    """The SET lines before a table's first write in its script, each ending in ;."""
    earlier = _earlier_in_script(ordered, first)
    return "".join(f"{each.text};\n" for each in earlier if each.kind == SETTING)


def write_of_pieces(table: str, pieces: list[BatchStatement],
                    ordered: list[BatchStatement], names: dict[str, str],
                    database: str) -> str:
    """A table's write as its notebook is built from it: each piece with the names it reads
    in dev, stacked with UNION ALL when there are several. A TRUNCATE before them makes it an
    INSERT OVERWRITE."""
    first = pieces[0]
    replaces = _pieces_and_mode(ordered, table, database)[1]
    first_values = _set_values(first, ordered)
    texts = []
    for each in pieces:
        text = insert_hive(each, names_by_then(ordered, each, names), database,
                           replaces and each is first)
        # The one write has the SET lines before its first piece, so a value set again since is
        # written into the piece that reads it.
        set_again = {name: value for name, value in _set_values(each, ordered).items()
                     if first_values.get(name) != value}
        texts.append(_filled_in(text, set_again))
    if len(texts) == 1:
        return texts[0]
    return stacked_hive(texts, _partitions_in_order(pieces, ordered, table))


def _partitions_in_order(pieces: list[BatchStatement], ordered: list[BatchStatement],
                         table: str) -> list[str]:
    """A table's partition columns in its own order, or, where nothing gives it, in that of the
    first PARTITION(...)."""
    known = known_table(ordered, table)
    if known is not None:
        return known.partitioned_by
    return insert_partitions(pieces[0])


def known_table(ordered: list[BatchStatement], table: str) -> Description | None:
    """A table a batch writes, as the statement that makes it or DESCRIBE gives it; None where
    neither does."""
    created = _table_created(ordered, table)
    if created is not None:
        return created
    for each in writes_to(ordered, table):
        if each.described is not None:
            return each.described
    return None


def proposed_write_of(ordered: list[BatchStatement],
                      first: BatchStatement, database: str
                      ) -> tuple[TableWrite | None, str]:
    """The write proposed for a converted table, and why: a Newest-version write where its
    first piece keeps the newest row of each Key (Toolbox 8.11, ticket 03), else as its
    writes show."""
    if first.newest is not None:
        return TableWrite.NEWEST_VERSION, first.newest.why
    return proposed_table_write(ordered, first.table, database)


def is_overwrite(statement: BatchStatement) -> bool:
    """Whether a write replaces what its table held: a CREATE ... AS, a query alone, or an
    INSERT OVERWRITE."""
    return statement.kind != INSERT or bool(statement.tree.args.get("overwrite"))


def static_partition(statement: BatchStatement) -> dict[str, str]:
    """The partition columns a write gives a value in its PARTITION(...), and each value's
    Hive."""
    if statement.kind != INSERT:
        return {}
    return {name: sql_text(value) for name, value in _static_values(statement.tree).items()}


def stacked_hive(texts: list[str], partitions: list[str]) -> str:
    """Several writes to one table, each an INSERT's Hive, as one write: the first one's
    INSERT, its query the UNION ALL of each one's, in order. Where a piece gives a partition
    column a value, each piece gives it as a column of its rows instead, at that column's
    place in `partitions`, the table's, so the one write fills each Partition from its rows.
    Each piece's CTEs go in the one WITH at its top; one named as a CTE of a piece before it is
    named <name>_<its piece's number>, and its piece reads it so."""
    inserts = [_trees_of(text)[0] for text in texts]
    _check_columns_line_up(inserts, partitions)
    ctes: list[exp.CTE] = []
    queries = []
    for number, insert in enumerate(inserts, 1):
        query = insert.expression.copy()
        ctes += _ctes_taken_off(insert, query, {cte.alias.lower() for cte in ctes}, number)
        _give_fixed_partitions(query, insert, partitions)
        queries.append(query)
    # Hive fills a table's columns by place, and a Stack matches them by name: each piece
    # names its columns as the first does.
    named = _output_names(_selects_stacked(queries[0])[0])
    for query, text in zip(queries[1:], texts[1:], strict=True):
        if _gives_one_each(query, named):
            _name_by_place(query, named, text)
    stacked = queries[0]
    for query in queries[1:]:
        stacked = exp.union(stacked, query, distinct=False)
    first = inserts[0].copy()
    first.set("with_", None)
    if any(_static_values(each) for each in inserts):
        _target(first).set("partition", exp.Partition(
            expressions=[exp.column(name_in_hive(name)) for name in partitions]))
    first.set("expression", stacked)
    if ctes:
        first.set("with_", exp.With(expressions=ctes))
    return tags_as_written(sql_text(first))


def _give_fixed_partitions(query: exp.Expression, insert: exp.Expression,
                           partitions: list[str]) -> None:
    """Have each SELECT of a query give each value its INSERT's PARTITION(...) fixes as a
    column, at its place among the partition columns its rows already give last, whose numbers
    in GROUP BY and ORDER BY follow them."""
    fixed = _static_values(insert)
    if not fixed:
        return
    given = [name for name in partitions if name not in fixed]
    for select in _selects_stacked(query):
        items = list(select.expressions)
        first_given = len(items) - len(given)
        own, by_name = items[:first_given], dict(zip(given, items[first_given:], strict=True))
        for name in partitions:
            own.append(by_name.get(name)
                       or exp.alias_(fixed[name].copy(), name_in_hive(name)))
        select.set("expressions", own)
    # _check_columns_line_up has each SELECT of a query give as many columns.
    _have_numbers_follow(query, {first_given + place: first_given + partitions.index(name) + 1
                                 for place, name in enumerate(given, 1)})


def _check_columns_line_up(inserts: list[exp.Expression], partitions: list[str]) -> None:
    """Refuse to stack an INSERT that still lists its columns, one of other partition columns,
    or one that gives another number of columns: a UNION ALL joins them by place."""
    counts = set()
    line_up = True
    for each in inserts:
        named = _target(each).args.get("partition")
        names = {(part.this if isinstance(part, exp.EQ) else part).name.lower()
                 for part in (named.expressions if named is not None else [])}
        line_up = line_up and not isinstance(each.this, exp.Schema) and names == set(partitions)
        for select in _selects_stacked(each.expression):
            if not any(_is_star(item) for item in select.expressions):
                counts.add(len(select.expressions) + len(_static_values(each)))
    if not line_up or len(counts) > 1:
        table = exp.table_name(_target(inserts[0]))
        raise ConversionRefused(
            f"several INSERTs write {table}, and the columns they fill can't be lined up. Put "
            "the table's CREATE TABLE in the script, and give every column in each INSERT")


def _ctes_taken_off(insert: exp.Expression, query: exp.Expression, taken: set[str],
                    number: int) -> list[exp.CTE]:
    """A stacked piece's CTEs, taken off its query, `query`, to go at the top of the one
    write: each named as one in `taken` renamed <name>_<number>, and the piece's query and
    its later CTEs reading it by that name."""
    with_ = query.args.get("with_")
    if with_ is None:
        with_ = insert.args.get("with_")
    query.set("with_", None)
    if with_ is None:
        return []
    ctes = [cte.copy() for cte in with_.expressions]
    renamed = {}
    for cte in ctes:
        if cte.alias.lower() in taken:
            new_name = f"{cte.alias}_{number}"
            renamed[cte.alias.lower()] = new_name
            cte.set("alias", exp.TableAlias(this=exp.to_identifier(new_name)))
    for tree in [query, *(cte.this for cte in ctes)]:
        _read_by_new_names(tree, renamed)
    return ctes


def _read_by_new_names(tree: exp.Expression, renamed: dict[str, str]) -> None:
    """Have `tree` read each CTE `renamed` names, old to new, by its new name, still called by
    its old one, so the columns it names through it are still found."""
    for table in tree.find_all(exp.Table):
        new = renamed.get(table.name.lower())
        if table.db or new is None:
            continue
        if not table.alias:
            table.set("alias", exp.TableAlias(this=exp.to_identifier(table.name)))
        table.set("this", exp.to_identifier(new))


def _static_values(insert: exp.Expression) -> dict[str, exp.Expression]:
    """An INSERT's PARTITION(...) values, by column."""
    partition = _target(insert).args.get("partition")
    if partition is None:
        return {}
    values = {}
    for part in partition.expressions:
        if isinstance(part, exp.EQ):
            values[part.this.name.lower()] = part.expression
    return values


def reads_itself(statement: BatchStatement, database: str) -> bool:
    """Whether a write reads the table it writes, as an incremental INSERT does."""
    return bool(_reads_of_its_own(statement, database))


def _reads_of_its_own(statement: BatchStatement, database: str) -> list[exp.Table]:
    """Each read, in a write, of the table it writes."""
    target = _target(statement.tree)
    return [table for table in statement.tree.find_all(exp.Table)
            if table is not target and _full_name(table, database) == statement.table]


def proposed_table_kind(ordered: list[BatchStatement], table: str,
                        database: str) -> tuple[TableKind | None, str]:
    """The kind proposed for a table a batch writes, Rebuilt or History, from what its writes
    do to the rows already there, never from what its query computes, and why, in words; or
    None, and why nothing is proposed, where the write doesn't say (Toolbox 8.10). `ordered`
    is the batch's statements in the order they run, and `table` is named as they name it.

    A write reading its own table, as an incremental INSERT does, is History, and so is a
    script's Final query (ticket 12). A DROP or a TRUNCATE of it before its first write, or a
    CREATE ... AS, or a query alone, is Rebuilt, but for a TRUNCATE before INSERTs that each
    give their Partition's value, which is History: write() replaces those Partitions alone;
    then by its first write: an INSERT INTO is History; an INSERT OVERWRITE with no PARTITION
    is Rebuilt; one giving each partition column its value, PARTITION (dt = ...), is History;
    one filling a Partition from its rows' own values, PARTITION (dt), has no proposal, as it
    may replace every Partition or only some."""
    writes, replaces = _pieces_and_mode(ordered, table, database)
    if any(reads_itself(each, database) for each in writes):
        return TableKind.HISTORY, "its write reads its own table, adding to the rows it holds"
    first = writes[0]
    for each in ordered[:ordered.index(first)]:
        if each.table != table or each.note not in _EMPTIED_FIRST:
            continue
        if each.note == DROPPED or not insert_partitions(first):
            return TableKind.REBUILT, _EMPTIED_FIRST[each.note]
        if _truncated_partition(each, ordered) is None:
            return _kind_after_a_truncate(writes)
    if is_final_query(first):
        return TableKind.HISTORY, _STORED_OUTSIDE
    if first.kind in _WRITTEN_WHOLE:
        return TableKind.REBUILT, _WRITTEN_WHOLE[first.kind]
    return _kind_of_insert(first, replaces=replaces)


def _kind_after_a_truncate(writes: list[BatchStatement]) -> tuple[TableKind, str]:
    """The kind proposed for a table with Partitions its script empties whole first, and why:
    write() replaces only the Partitions it fills, which its script names, or its rows do."""
    if all(set(insert_partitions(each)) == set(static_partition(each)) for each in writes):
        return TableKind.HISTORY, ("write() replaces only the Partitions it fills, though its "
                                   "script empties the whole table")
    return TableKind.REBUILT, ("its script empties it first, so its query gives the whole "
                               "table; write() still keeps a Partition the query doesn't fill")


def is_final_query(statement: BatchStatement) -> bool:
    """Whether a batch's statement is its script's Final query, a query a Saved table is made
    of, as batch_statements marks it (ticket 11). Only a query that writes a table is marked,
    so its kind is QUERY."""
    return statement.final_query


# Why a Final query's table is proposed a History table with a New-rows write (Toolbox 8.10).
_STORED_OUTSIDE = "a Final query's rows are stored outside the script, as a table that grows"


# Why a table is proposed Rebuilt when its script drops or empties it before its first write,
# by the DROP's or the TRUNCATE's note; and when its first write is a CREATE ... AS or a query
# alone.
_EMPTIED_FIRST = {DROPPED: "its script drops it first, then writes it whole",
                  TRUNCATED: "its script empties it first, then writes it whole"}
_WRITTEN_WHOLE = {CREATE_AS: "its CREATE ... AS writes it whole",
                  QUERY: "it is a query alone, which each write writes whole"}


def _kind_of_insert(insert: BatchStatement, *, replaces: bool) -> tuple[TableKind | None, str]:
    """The kind proposed for a table from its first write, an INSERT, and why, as
    proposed_table_kind says; `replaces` says its write replaces what a Partition held."""
    if not replaces:
        return TableKind.HISTORY, "its INSERT INTO adds rows to the ones it holds"
    named = insert_partitions(insert)
    if not named:
        return (TableKind.REBUILT,
                "its INSERT OVERWRITE names no Partition, so it replaces the whole table")
    filled = [column for column in named if column not in static_partition(insert)]
    if not filled:
        return (TableKind.HISTORY,
                "its INSERT OVERWRITE replaces each Partition it writes, keeping the others")
    return None, (f"its INSERT OVERWRITE fills {in_words(filled)} from its rows' own values, "
                  f"PARTITION ({', '.join(named)}), so it may replace every Partition or only "
                  "some")


def proposed_table_write(ordered: list[BatchStatement], table: str,
                         database: str) -> tuple[TableWrite | None, str]:
    """How each write of a table a batch writes is proposed to add its rows, from its first
    write, and why (Toolbox 8.10, ticket 12): a Final query's is a New-rows write; an INSERT
    INTO appends; an INSERT OVERWRITE with a PARTITION, a value given or filled from its rows,
    replaces each Partition it writes. None, and why, where none of the three fits, as for an
    INSERT OVERWRITE of the whole table that reads it; None and "" for a table proposed
    Rebuilt, which has no write to decide, but for one whose write() keeps some Partitions,
    which says so. `ordered` and `table` are as proposed_table_kind takes them."""
    pieces, replaces = _pieces_and_mode(ordered, table, database)
    if proposed_table_kind(ordered, table, database)[0] == TableKind.REBUILT:
        why = ""
        if truncate_write_skips(ordered, pieces) is not None:
            why = "nothing to answer: only a History table has a WRITE"
        return None, why
    first = pieces[0]
    if is_final_query(first):
        return TableWrite.NEW_ROWS, _STORED_OUTSIDE
    if first.kind != INSERT:
        return None, "its write makes the table, so nothing says how a later write adds rows"
    if not replaces:
        return TableWrite.APPEND, "its INSERT INTO adds every row it gives"
    if insert_partitions(first):
        insert = "its INSERT OVERWRITE" if is_overwrite(first) else "write()"
        return (TableWrite.REPLACE_PARTITION,
                f"{insert} replaces each Partition it writes, keeping the others")
    return None, "its INSERT OVERWRITE writes the whole table again, from the rows it holds"


def names_by_then(ordered: list[BatchStatement], statement: BatchStatement,
                  names: dict[str, str]) -> dict[str, str]:
    """The tables a statement reads as their copies in dev: each the batch makes before it,
    and the one it writes. A table it reads that the batch writes only later is read as it
    was."""
    before = {each.table for each in ordered[:ordered.index(statement)]
              if each.kind in MAKES}
    return {table: dev for table, dev in names.items()
            if table in before or table == statement.table}


def with_dev_names(statement: BatchStatement, names: dict[str, str], database: str) -> str:
    """A statement's Hive with each table the batch writes named as its copy in the Dev
    Database: through sqlglot's tree where it read the statement, else by the names as
    written, `db.table` with or without backticks."""
    if statement.tree is None or isinstance(statement.tree, exp.Command):
        text = statement.text
        for table, dev in names.items():
            database_name, short = split_table_name(table)
            text = re.sub(rf"(?<![\w.`])`?{re.escape(database_name)}`?\.`?{re.escape(short)}`?"
                          r"(?![\w`])", dev, text, flags=re.IGNORECASE)
        return text
    tree = statement.tree.copy()
    for table in list(tree.find_all(exp.Table)):
        dev = names.get(_full_name(table, database))
        if dev is not None:
            dev_database, short = split_table_name(dev)
            table.set("db", exp.to_identifier(dev_database))
            table.set("this", exp.to_identifier(short))
    return tags_as_written(sql_text(tree))


def original_hive(statement: BatchStatement, database: str) -> str:
    """The original for compare, with a folded Final query's Staging tables in its WITH.

    Its script can drop those tables before compare runs. Keep the original names of
    every source, even those the converted query reads from Dev.
    """
    if statement.kind == QUERY and statement.folded:
        return with_dev_names(statement, {}, database)
    return statement.text


def needs_original_database(statement: BatchStatement) -> bool:
    """Whether the original has a target or source named without its Database."""
    tree = statement.tree
    if tree is None:
        return False
    if statement.kind != QUERY and not _target(tree).db:
        return True
    return any(not source.db for source in _comparison_sources(tree))


def _comparison_sources(tree: exp.Expression) -> list[exp.Table]:
    """Include the right side of SEMI and ANTI joins, which selected_sources skips.
    Only an unqualified name can stand for a CTE visible in this scope."""
    sources = []
    for scope in traverse_scope(tree):
        ctes = {name.lower() for name in scope.cte_sources}
        for table in scope.tables:
            if bool(table.db) or table.name.lower() not in ctes:
                sources.append(table)
    return sources


@dataclass
class ComparisonTarget:
    """What a compare reads the original as: `table`, the one warehouse table its Hive makes or
    writes, or None for the one query or write to Dev itself, whose Hive is `text`.

    For a warehouse table, `text` is the CREATE ... AS that makes it, "" for none, which pairs
    its unnamed columns with the Saved table's; `created` its columns, partition columns last,
    as its CREATE gives them; `listed` those its INSERTs list; and `selected` the names convert
    gives an INSERT's own columns where nothing said the table's."""

    table: str | None
    text: str = ""
    created: list[str] = field(default_factory=list)
    listed: list[str] = field(default_factory=list)
    selected: list[str] = field(default_factory=list)


def comparison_target(file: str, text: str, database: str, dev: str) -> ComparisonTarget:
    """The one original warehouse table, or the one query or write to Dev itself. Only a query
    or a write to Dev needs its Script tags filled."""
    try:
        statements = batch_statements([(file, text)], database, dev)
    except sqlglot.errors.SqlglotError as error:
        raise ConversionRefused("the original Hive could not be read") from error
    pieces = [each for each in statements if each.kind != SETTING]
    targets = {each.table for each in pieces}
    if len(targets) != 1 or any(each.kind not in MAKES for each in pieces):
        raise ConversionRefused("the original needs one query or one table")
    for each in pieces:
        _check_comparison_selects(each.tree)
        if each.kind != QUERY and _target(each.tree).catalog:
            raise ConversionRefused("use a two-part name like reports.late for the table")
    [target] = targets
    if target is None:
        raise ConversionRefused("the original needs a table name")
    if target.lower() != dev.lower():
        return _original_table(pieces, target)
    writes = writes_to(pieces, target)
    if len(writes) != 1:
        raise ConversionRefused(f"there must be one query to compare with {dev}")
    return ComparisonTarget(None, writes[0].text)


def _original_table(pieces: list[BatchStatement], target: str) -> ComparisonTarget:
    """The original table, and what its statements say of its columns' names."""
    for each in pieces:
        if each.kind == CREATE_AS and not isinstance(each.tree.this, exp.Schema):
            selects = _selects_stacked(each.tree.expression)
            items = selects[0].expressions if selects else []
            created = [_hive_name(item, place).lower() for place, item in enumerate(items)]
            if any(_is_star(item) for item in items):
                created = []
            return ComparisonTarget(target, readable_tags(each.text), created)
    create = create_of(pieces, target)
    if create is not None:
        return ComparisonTarget(target, created=list(created_columns(create)[0]))
    first = pieces[0]
    if all(each.listed_columns for each in pieces):
        return ComparisonTarget(target, listed=list(
            dict.fromkeys([*first.listed_columns, *insert_partitions(first)])))
    return ComparisonTarget(target, selected=_names_convert_gives(first))


def _names_convert_gives(insert: BatchStatement) -> list[str]:
    """The names convert gives the columns an INSERT fills where only its SELECT names them,
    partition columns last; [] where a `*` or a UNION's column with no name leaves one out."""
    query = _query_with(insert.tree.expression, insert.tree.args.get("with_"))
    [named] = read_hive(columns_named(sql_text(query)).hive)
    selects = _selects_stacked(named)
    names = _output_names(selects[0]) if selects else []
    if not all(names) or "*" in names:
        return []
    return list(dict.fromkeys([*names, *insert_partitions(insert)]))


def comparison_query(hive: str, dev: str, database: str, columns: list[str],
                     partitions: list[str]) -> tuple[str, dict[str, object] | None]:
    """Just the query of a converted SELECT or a write to Dev itself. An INSERT can
    supply a Partition outside the SELECT, as a workbook does for the chosen team.
    Compare those rows in that Partition, even when a newer Partition exists."""
    try:
        trees = read_hive(hive)
    except sqlglot.errors.SqlglotError as error:
        raise ConversionRefused("check the values on the Script tag Decision lines") from error
    if len(trees) != 1:
        raise ConversionRefused("the filled query must be a single statement")
    [tree] = trees
    if isinstance(tree, exp.Insert):
        insert = BatchStatement("the original", 1, hive, tree, INSERT)
        # With no PARTITION(...), its rows give each partition column as any other.
        partitioned_by = partitions if insert_partitions(insert) else []
        dev_table = Description(dev, dict.fromkeys(columns, ""), partitioned_by=partitioned_by)
        _fill_by_place(insert, dev_table, columns, is_alone=True)
        tree = insert.tree
        if isinstance(tree.this, exp.Schema):
            raise ConversionRefused(f"its INSERT lists columns that don't pair with {dev}'s")
    query = _query_against_dev(tree, dev, database)
    _check_comparison_selects(query)
    chosen = None
    if isinstance(tree, exp.Insert) and _target(tree).args.get("partition"):
        chosen = _add_compare_partition(tree, query, partitions)
    for source in _comparison_sources(query):
        if _full_name(source, database) == dev.lower():
            raise ConversionRefused(f"the original query reads {dev} itself")
        if not source.db:
            source.set("db", exp.to_identifier(database))
    return sql_text(query), chosen


def _check_comparison_selects(tree: exp.Expression) -> None:
    """Hive needs a column after SELECT even where the parser accepts an empty list."""
    if any(not select.expressions for select in tree.find_all(exp.Select)):
        raise ConversionRefused("each SELECT needs at least one column")


def _query_against_dev(tree: exp.Expression, dev: str, database: str) -> exp.Expression:
    """A read alone, keeping the WITH of an INSERT or CREATE AS that writes to Dev."""
    query = tree
    if isinstance(tree, (exp.Insert, exp.Create)):
        if _full_name(_target(tree), database) != dev.lower():
            raise ConversionRefused("the write no longer names the Dev table")
        query = tree.expression
        if query is None:
            raise ConversionRefused("the original write needs a query")
        if tree.args.get("with_") is not None:
            if query.args.get("with_") is not None:
                raise ConversionRefused("the write and its query each have a WITH")
            query = _query_with(query, tree.args["with_"])
    if (not isinstance(query, _QUERIES)
            or query.find(exp.Into, exp.DML, exp.DDL, exp.Command) is not None):
        raise ConversionRefused("the original needs a SELECT that only reads rows")
    return query


def _add_compare_partition(insert: exp.Insert, query: exp.Expression, partitions: list[str]
                           ) -> dict[str, object]:
    """Include the literal values from PARTITION(...) as columns of the SELECT."""
    values = _static_values(insert)
    if (not isinstance(query, exp.Select) or not values or set(values) != set(partitions)
            or len(_target(insert).args["partition"].expressions) != len(values)):
        raise ConversionRefused("the INSERT needs one fixed value for each partition column")
    chosen = {}
    for name, value in values.items():
        if not isinstance(value, exp.Literal):
            raise ConversionRefused(f"the Partition needs a fixed value for {name}")
        chosen[name] = value.this
        query.select(exp.alias_(value.copy(), name), copy=False)
    return chosen


def insert_hive(statement: BatchStatement, names: dict[str, str], database: str,
               overwrite: bool) -> str:
    """The Hive of a write as its Saved table makes it: a CREATE ... AS as an INSERT OVERWRITE
    of its query, an INSERT as written, INSERT OVERWRITE when `overwrite`, as a TRUNCATE before
    an INSERT INTO makes it; each table `names` holds named as its copy in dev, those the
    batch writes before it, as names_by_then gives them."""
    swapped = _trees_of(with_dev_names(statement, names, database))[0]
    written = exp.to_table(names[statement.table])
    if statement.kind == CREATE_AS:
        swapped = exp.Insert(this=written, expression=swapped.expression, overwrite=True)
    elif statement.kind == QUERY:
        swapped = exp.Insert(this=written, expression=swapped, overwrite=True)
    elif overwrite:
        swapped.set("overwrite", True)
    # Each Script tag as the script wrote it, bare, not in the backticks it was read in.
    return tags_as_written(sql_text(swapped))


def created_columns(statement: BatchStatement) -> tuple[dict[str, str], list[str]]:
    """A CREATE TABLE's columns and their types, its partition columns among them, and its
    partition columns, in order."""
    columns = {}
    for each in statement.tree.this.expressions:
        if isinstance(each, exp.ColumnDef):
            columns[each.name.lower()] = sql_text(each.args["kind"]).lower()
    partitions = []
    for each in statement.tree.find_all(exp.PartitionedByProperty):
        for column in each.this.expressions:
            if isinstance(column, exp.ColumnDef):
                columns[column.name.lower()] = sql_text(column.args["kind"]).lower()
                partitions.append(column.name.lower())
    return columns, partitions


def created_storage(statement: BatchStatement) -> dict[str, str]:
    """What a CREATE says of the table's files, as a Table reference's arguments: stored_as,
    from STORED AS ORC or PARQUET, and location, from LOCATION; each only when it says it."""
    storage = {}
    for each in statement.tree.find_all(exp.FileFormatProperty):
        stored_as = each.name.upper()
        if stored_as in _STORED_AS:
            storage["stored_as"] = stored_as
    for each in statement.tree.find_all(exp.LocationProperty):
        storage["location"] = each.this.name
    return storage


def selected_columns(statement: BatchStatement) -> list[str]:
    """The names of the columns a write's query gives, as its SELECT names them: for a table
    whose Statement didn't build, which no type is known for."""
    query = statement.tree if statement.kind == QUERY else statement.tree.expression
    if not isinstance(query, _QUERIES):
        return []
    return [name.lower() for name in query.named_selects]


# Hive's names for the types sqlglot works out for a query's columns: one not here, such as a
# decimal's, whose precision it would need, is left untold.
_HIVE_TYPES = {
    exp.DataType.Type.TINYINT: "tinyint", exp.DataType.Type.SMALLINT: "smallint",
    exp.DataType.Type.INT: "int", exp.DataType.Type.BIGINT: "bigint",
    exp.DataType.Type.FLOAT: "float", exp.DataType.Type.DOUBLE: "double",
    exp.DataType.Type.VARCHAR: "string", exp.DataType.Type.TEXT: "string",
    exp.DataType.Type.BOOLEAN: "boolean", exp.DataType.Type.DATE: "date",
    exp.DataType.Type.TIMESTAMP: "timestamp",
}


def typed_selected_columns(statement: BatchStatement,
                           types: dict[str, dict[str, str]]) -> dict[str, str]:
    """The columns a write's query gives, as its SELECT names them, each with the type
    sqlglot works out from the tables it reads, `types` each table's columns by its name, such
    as {"ops.jobs": {"team": "string"}}: for a query kept whole as Hive, whose Statement gives
    none. A column whose type it can't tell, or whose type has a size or precision, is "";
    every column is "" when sqlglot can't read the query."""
    columns = dict.fromkeys(selected_columns(statement), "")
    if not columns:
        return columns
    typed = _typed_query(statement, types)
    if typed is None:
        return columns
    for select in typed.selects:
        name = select.alias_or_name.lower()
        if name in columns and select.type is not None and not select.type.expressions:
            columns[name] = _HIVE_TYPES.get(select.type.this, "")
    return columns


def _typed_query(statement: BatchStatement, types: dict[str, dict[str, str]]
                 ) -> exp.Expression | None:
    """A write's query with each `*` written out and each type sqlglot works out from `types`,
    as typed_selected_columns takes them; None when it can't."""
    query = (statement.tree if statement.kind == QUERY else statement.tree.expression).copy()
    # A WITH written before INSERT hangs on the INSERT: its query reads it all the same.
    if statement.kind != QUERY and statement.tree.args.get("with_"):
        query.set("with_", statement.tree.args["with_"].copy())
    schema: dict[str, dict[str, dict[str, str]]] = {}
    for name, known in types.items():
        database, table = split_table_name(name)
        schema.setdefault(database, {})[table] = {column: kind for column, kind in known.items()
                                                  if kind}
    try:
        return typed_hive(query, schema)
    # Hive sqlglot reads but can't qualify, such as a column its schema lacks, may raise a
    # KeyError or ValueError of its own: the types are then left untold, as for any error.
    except (sqlglot.errors.SqlglotError, KeyError, ValueError):
        return None


def insert_partitions(statement: BatchStatement) -> list[str]:
    """The columns an INSERT's PARTITION(...) names, in order: none for another statement."""
    if statement.kind != INSERT:
        return []
    partition = _target(statement.tree).args.get("partition")
    if partition is None:
        return []
    return [(part.this if isinstance(part, exp.EQ) else part).name.lower()
            for part in partition.expressions]



# --- Staging tables: kept, or folded into the tables that read them ---------------------------

# A staging table's choice: folded, a Derived table in each statement that reads it, or kept, a
# Saved table of its own.
FOLD = "fold"
KEEP = "keep"


def staging_tables(statements: list[BatchStatement]) -> dict[str, str]:
    """Each staging table of a batch, with the choice proposed for it: a table one CREATE ...
    AS, or a view, writes and a statement after it reads (a view since Toolbox 8.11, ticket
    03). Fold is proposed for a temporary table, or one a DROP later in its script removes;
    keep for the rest. A write the script makes again after its readers, for the next run, is
    no write here (ticket 02). A table one INSERT writes, read after, that its script fills
    again for the next run, as a state-based script's staging table is, is one too, proposed
    kept until a Newest-version write reads it (refilled_for_newest_version)."""
    found = {}
    for each in statements:
        if each.kind not in (CREATE_AS, INSERT) or each.tree is None or each.table in found:
            continue
        later = writes_after_their_readers(statements, each.table)
        kinds = MAKES if each.kind == CREATE_AS else WRITES
        writes = [other for other in statements if other.table == each.table
                  and other.kind in kinds and not _is_among(other, later)]
        if len(writes) != 1 or writes[0] is not each or not readers_after(statements, each):
            continue
        if each.kind == INSERT:
            if later and _is_foldable_insert(each):
                found[each.table] = KEEP
            continue
        scratch = each.note == TEMPORARY or _is_dropped_after(statements, each)
        found[each.table] = FOLD if scratch else KEEP
    return found


def _is_among(statement: BatchStatement, statements: list[BatchStatement]) -> bool:
    """Whether a statement is one of `statements`, itself, not one equal to it: two of one
    script may hold the same Hive."""
    return any(each is statement for each in statements)


def with_folded(statements: list[BatchStatement]) -> list[BatchStatement]:
    """Each statement, after those folded into it."""
    found: list[BatchStatement] = []
    for each in statements:
        found += [*with_folded(each.folded), each]
    return found


def _is_foldable_insert(insert: BatchStatement) -> bool:
    """Whether an INSERT's query alone gives every row it writes, so it can be folded as a
    CREATE ... AS is: one with no WITH of its own before it and no Partition named, whose rows
    are each of its query's."""
    return (isinstance(insert.tree, exp.Insert) and insert.tree.args.get("with_") is None
            and insert.tree.args.get("with") is None and not static_partition(insert))


def readers_after(statements: list[BatchStatement],
                  writer: BatchStatement) -> list[BatchStatement]:
    """Each statement that reads the table `writer` writes, after it: one earlier in the same
    script reads the table as it was before."""
    return [each for each in statements
            if writer.table in each.reads and each is not writer
            and not (each.script == writer.script and each.line < writer.line)]


def writes_after_their_readers(statements: list[BatchStatement],
                               table: str) -> list[BatchStatement]:
    """Each write of `table` that comes, in its script, after the last write there of another
    table that reads it after one of its own writes (Toolbox 8.11, ticket 02). Those readers
    saw the writes before, which are the table's logic; each write after them only leaves the
    state the next run reads, a note in its Conversion. Empty for a table no write reads
    between its writes, whose writes are all its logic, as before. A read in another script
    splits nothing: it runs after every write of the table there. Nor does a write's read of
    its own table, which its `reads` never names."""
    writes = writes_to(statements, table)
    after_readers = []
    for script in dict.fromkeys(each.script for each in writes):
        first_line = min(each.line for each in writes if each.script == script)
        read_lines = [each.line for each in statements
                      if each.script == script and each.kind in WRITES
                      and table in each.reads and each.line > first_line]
        if read_lines:
            after_readers += [each for each in writes
                              if each.script == script and each.line > max(read_lines)]
    return after_readers


def _is_dropped_after(statements: list[BatchStatement], writer: BatchStatement) -> bool:
    """Whether a DROP later in its script removes the table `writer` writes."""
    for each in statements:
        same_table = each.table == writer.table and each.script == writer.script
        if same_table and each.line > writer.line and each.note == DROPPED:
            return True
    return False


def fold_staging(statements: list[BatchStatement], choices: dict[str, str],
                 database: str, found: dict[str, str] | None = None
                 ) -> tuple[list[str], list[str]]:
    """Fold each staging table of `found`, by default staging_tables', whose choice,
    `choices`' or else the one proposed, is fold: its query a CTE of each statement after it
    that reads it, and its write and each other statement of the table nothing. The last is
    folded first, so a staging table read by another's query is folded into what that one
    is folded into. A table one of them can't take, one sqlglot didn't read as an INSERT or a
    CREATE, or one holding a CTE of a name the fold needs, is kept, and its note says why. The
    tables folded, and those kept that it couldn't fold."""
    folded, unfoldable = [], []
    if found is None:
        found = staging_tables(statements)
    for table, proposed in reversed(found.items()):
        if choices.get(table, proposed) != FOLD:
            continue
        later = writes_after_their_readers(statements, table)
        writer = next(each for each in statements if each.table == table
                      and each.kind in (CREATE_AS, INSERT)
                      and not _is_among(each, later))
        readers = [each for each in readers_after(statements, writer)
                   if each.kind != NOTHING and not _is_among(each, later)]
        query = writer.tree.expression
        if not all(_is_foldable_into(reader, table, query) for reader in readers):
            writer.note = KEPT
            unfoldable.append(table)
            continue
        for reader in readers:
            _fold_into(reader, table, query, database)
            reader.folded.append(writer)
        read_by = [reader.table or "a query" for reader in readers]
        note = FOLDED.format(readers=in_words(read_by))
        # Its DROPs too, before its CREATE as well as after, and each write of it again for the
        # next run: it has no Saved table to make new. What they read is read where it is
        # folded, so they read nothing.
        for each in statements:
            if each.table == table and each.kind in (CREATE_AS, CREATE, INSERT, NOTHING):
                each.kind, each.note, each.reads = NOTHING, note, []
        folded.append(table)
    return list(reversed(folded)), list(reversed(unfoldable))


def _is_foldable_into(reader: BatchStatement, table: str, query: exp.Expression) -> bool:
    """Whether a statement can take a staging table's query as CTEs of its own: an INSERT, a
    CREATE ... AS or a query that writes a table, as a Final query does, sqlglot read, holding
    no CTE of the table's name, nor of one the query's own WITH names."""
    is_a_write = isinstance(reader.tree, (exp.Insert, exp.Create))
    if not is_a_write and reader.kind != QUERY:
        return False
    needed = {split_table_name(table)[1]} | {cte.alias_or_name.lower()
                                             for cte in query.find_all(exp.CTE)}
    return all(cte.alias_or_name.lower() not in needed for cte in reader.tree.find_all(exp.CTE))


def _fold_into(reader: BatchStatement, table: str, query: exp.Expression,
               database: str) -> None:
    """Make a staging table's query CTEs of a statement that reads it: its own WITH's first,
    then itself, named for the table, which each of the statement's reads of the table now
    reads; and what the statement reads, again."""
    short = split_table_name(table)[1]
    tree = reader.tree
    for each in list(tree.find_all(exp.Table)):
        if _full_name(each, database) == table:
            each.replace(exp.Table(this=exp.to_identifier(short), alias=each.args.get("alias")))
    # An INSERT holds its own WITH, as Hive writes it before INSERT; a CREATE ... AS, its
    # query; a query, itself.
    holder = tree
    if isinstance(tree, exp.Create):
        holder = tree.expression
    key = _with_key(holder)
    copied = _with_subqueries_named_apart(query.copy(), tree, short)
    own = copied.args.get(_with_key(copied))
    copied.set(_with_key(copied), None)
    cte = exp.CTE(this=copied, alias=exp.TableAlias(this=exp.to_identifier(short)))
    earlier = holder.args.get(key)
    holder.set(key, exp.With(expressions=[*(own.expressions if own else []), cte,
                                          *(earlier.expressions if earlier else [])]))
    # A query writes no table of its own to leave out of what it reads.
    writes = None
    if reader.kind != QUERY:
        writes = reader.table
    reader.reads = _tables_it_reads(tree, writes, database)


def _with_subqueries_named_apart(query: exp.Expression, reader: exp.Expression,
                                 short: str) -> exp.Expression:
    """A staging table's query with each subquery named as one of the reader's is, such as
    u, named for the table too, u_<short>, and each column read from it: a statement's Derived
    tables need names of their own (Toolbox 8.11, ticket 03, which folds a view, often
    written with the same names as the table reading it)."""
    taken = {each.alias.lower() for each in reader.find_all(exp.Subquery) if each.alias}
    for subquery in list(query.find_all(exp.Subquery)):
        name = subquery.alias
        if not name or name.lower() not in taken:
            continue
        apart = f"{name}_{short}"
        subquery.set("alias", exp.TableAlias(this=exp.to_identifier(apart)))
        for column in query.find_all(exp.Column):
            if column.table.lower() == name.lower():
                column.set("table", exp.to_identifier(apart))
    return query


def _with_key(tree: exp.Expression) -> str:
    """The name sqlglot keeps a statement's WITH under: "with_" in newer versions."""
    return "with_" if "with_" in type(tree).arg_types else "with"


# --- The Newest-version write: a write that keeps the newest row of each Key ------------------

# Why a write is proposed a Newest-version write, by how its script kept one row per Key.
_KEPT_BY_ROW_NUMBER = ("its write keeps, of its new rows and the rows it holds, the row with "
                       "the highest {version} for each {key}, by ROW_NUMBER() kept at 1")
_KEPT_BY_MAX = ("its write keeps, of its new rows and the rows it holds, the row with the "
                "highest {version} for each {key}, by a join to MAX({version})")


@dataclass
class _Keeper:
    """Where a write keeps one row per Key: the SELECT that keeps it, the UNION ALL of its new
    rows and the rows the table holds (the branches reading the table), and the Key and the
    Version column by its own names; and what to take out to leave the new rows alone."""

    select: exp.Select
    union: exp.Expression
    held: list[exp.Expression]
    key: list[str]
    version: str
    why: str
    rank: exp.Expression | None = None  # ROW_NUMBER's column, taken out with its WHERE
    join: exp.Join | None = None  # the join to MAX(...), taken out


def refilled_for_newest_version(statements: list[BatchStatement], found: dict[str, str],
                                database: str) -> list[str]:
    """Each staging table of `found` one INSERT writes, filled again for the next run, that a
    write's new rows read where the write keeps the newest row of each Key, so folding it is
    proposed: the Newest-version write reads its own rows, so the rows the next run would read
    from the staging table are the table's own (Toolbox 8.11, ticket 03)."""
    inserted = {each.table for each in statements if each.kind == INSERT}
    refilled = [table for table, choice in found.items()
                if choice == KEEP and table in inserted]
    proposed = []
    for each in statements:
        keeper = _keeper_of(each, database) if each.kind == INSERT else None
        if keeper is None:
            continue
        new_rows = [branch for branch in _union_branches(keeper.union)
                    if branch not in keeper.held]
        for branch in new_rows:
            proposed += [table for table in _tables_it_reads(branch, None, database)
                         if table in refilled]
        # A staging table the CTEs read, which the new rows read in turn.
        for cte in _ctes_of(each.tree).values():
            if any(_reads_cte(branch, cte.alias_or_name) for branch in new_rows):
                proposed += [table for table in _tables_it_reads(cte.this, None, database)
                             if table in refilled]
    return list(dict.fromkeys(proposed))


def make_newest_version_writes(statements: list[BatchStatement], database: str) -> None:
    """Make each INSERT that keeps, for each Key, the row with the highest version, of its new
    rows and the rows its table holds, a Newest-version write (Toolbox 8.11, ticket 03): its
    query the new rows alone, with the branch reading its own table, and the ROW_NUMBER kept at
    1 or the join to MAX(...), taken out, and each CTE nothing reads any more; and its `newest`
    the Key and the Version column its write() keeps the newest row by."""
    for each in statements:
        if each.kind != INSERT:
            continue
        keeper = _keeper_of(each, database)
        if keeper is None:
            continue
        _leave_the_new_rows(keeper)
        _without_unread_ctes(each.tree)
        each.tree = _without_pass_throughs(each.tree)
        each.reads = _tables_it_reads(each.tree, each.table, database)
        each.newest = NewestVersion(keeper.key, keeper.version, keeper.why)


def _keeper_of(statement: BatchStatement, database: str) -> _Keeper | None:
    """Where an INSERT keeps one row per Key by the highest of a column, of a UNION ALL one of
    whose branches reads the table it writes: the one such SELECT, whose Key and Version column
    its rows give by name; None where there is none, or more than one."""
    tree = statement.tree
    if not isinstance(tree, exp.Insert) or statement.table is None:
        return None
    ctes = _ctes_of(tree)
    given = set(static_partition(statement))
    if isinstance(tree.expression, exp.Query):
        given |= set(tree.expression.named_selects)
    found = []
    for select in tree.find_all(exp.Select):
        keeper = _row_number_keeper(select, ctes) or _max_keeper(select, ctes)
        if keeper is None:
            continue
        keeper.held = [branch for branch in _union_branches(keeper.union)
                       if statement.table in _tables_it_reads(branch, None, database)]
        new_rows = len(_union_branches(keeper.union)) - len(keeper.held)
        if keeper.held and new_rows and {*keeper.key, keeper.version} <= given:
            found.append(keeper)
    return found[0] if len(found) == 1 else None


def _row_number_keeper(select: exp.Select, ctes: dict[str, exp.CTE]) -> _Keeper | None:
    """A SELECT keeping, of the rows of the query it reads, those whose ROW_NUMBER() OVER
    (PARTITION BY <key> ORDER BY <version> DESC) is 1, that query reading a UNION ALL."""
    where = select.args.get("where")
    if where is None or not isinstance(where.this, exp.EQ):
        return None
    sides = [where.this.this, where.this.expression]
    columns = [side for side in sides if isinstance(side, exp.Column)]
    ones = [side for side in sides if isinstance(side, exp.Literal) and side.name == "1"]
    ranked = _query_read(select, ctes)
    if not columns or not ones or not isinstance(ranked, exp.Select):
        return None
    ranks = [each for each in ranked.expressions if each.alias_or_name == columns[0].name
             and isinstance(each.unalias(), exp.Window)]
    if not ranks:
        return None
    rank = ranks[0]
    window = rank.unalias()
    order = window.args.get("order")
    by = window.args.get("partition_by") or []
    if (not isinstance(window.this, exp.RowNumber) or order is None
            or len(order.expressions) != 1 or not order.expressions[0].args.get("desc")
            or not isinstance(order.expressions[0].this, exp.Column)
            or not by or not all(isinstance(each, exp.Column) for each in by)):
        return None
    union = _query_read(ranked, ctes)
    if union is None:
        return None
    key = [each.name for each in by]
    version = order.expressions[0].this.name
    why = _KEPT_BY_ROW_NUMBER.format(version=version, key=in_words(key))
    return _Keeper(select, union, [], key, version, why, rank=rank)


def _max_keeper(select: exp.Select, ctes: dict[str, exp.CTE]) -> _Keeper | None:
    """A SELECT keeping, of the rows of a UNION ALL it reads, those matching MAX(<version>)
    for each Key, by one join to a query of GROUP BY <key> and MAX(...), on each."""
    joins = select.args.get("joins") or []
    if len(joins) != 1 or joins[0].side or joins[0].kind not in ("", "INNER"):
        return None
    join = joins[0]
    most = _query_read(join, ctes)
    if not isinstance(most, exp.Select) or most.args.get("group") is None:
        return None
    grouped = [each.name for each in most.args["group"].expressions
               if isinstance(each, exp.Column)]
    maxed = [each for each in most.expressions if isinstance(each.unalias(), exp.Max)
             and isinstance(each.unalias().this, exp.Column)]
    if len(maxed) != 1 or len(most.expressions) != len(grouped) + 1:
        return None
    matched = _join_matches(join, select)
    if matched is None or set(matched) != {*grouped, maxed[0].alias_or_name}:
        return None
    union = _query_read(select, ctes)
    if union is None:
        return None
    key = [matched[each] for each in grouped]
    version = matched[maxed[0].alias_or_name]
    why = _KEPT_BY_MAX.format(version=version, key=in_words(key))
    return _Keeper(select, union, [], key, version, why, join=join)


def _join_matches(join: exp.Join, select: exp.Select) -> dict[str, str] | None:
    """Each column of a joined query matched with = to a column of the query FROM reads, by
    the joined query's name for it; None where ON holds anything else."""
    on = join.args.get("on")
    joined = join.this.alias_or_name
    source = select.args["from_"].this.alias_or_name if select.args.get("from_") else None
    matched = {}
    for part in (on.flatten() if isinstance(on, exp.And) else [on]):
        if not isinstance(part, exp.EQ) or not all(isinstance(side, exp.Column)
                                                   for side in (part.this, part.expression)):
            return None
        sides = {side.table: side.name for side in (part.this, part.expression)}
        if set(sides) != {joined, source}:
            return None
        matched[sides[joined]] = sides[source]
    return matched


def _query_read(holder: exp.Expression, ctes: dict[str, exp.CTE]) -> exp.Expression | None:
    """The query a SELECT's FROM, or a join, reads: a subquery's, or a CTE's by its name."""
    source = holder.args.get("from_") if isinstance(holder, exp.Select) else holder
    if source is None:
        return None
    read = source.this
    if isinstance(read, exp.Subquery):
        return read.this
    if isinstance(read, exp.Table) and not read.db and read.name.lower() in ctes:
        return ctes[read.name.lower()].this
    return None


def _union_branches(query: exp.Expression) -> list[exp.Expression]:
    """Each query a UNION ALL stacks, in order, or the query itself."""
    if isinstance(query, exp.Union) and not query.args.get("distinct"):
        return [*_union_branches(query.this), *_union_branches(query.expression)]
    return [query]


def _ctes_of(tree: exp.Expression) -> dict[str, exp.CTE]:
    """Each CTE a statement holds, by its name in small letters."""
    return {cte.alias_or_name.lower(): cte for cte in tree.find_all(exp.CTE)}


def _reads_cte(query: exp.Expression, name: str) -> bool:
    """Whether a query reads the CTE called `name`."""
    return any(not table.db and table.name.lower() == name.lower()
               for table in query.find_all(exp.Table))


def _leave_the_new_rows(keeper: _Keeper) -> None:
    """A keeper's rows made its new rows alone: the branches reading its own table out of the
    UNION ALL, and the ROW_NUMBER and its WHERE, or the join to MAX(...), taken out."""
    new_rows = [branch for branch in _union_branches(keeper.union) if branch not in keeper.held]
    stacked = new_rows[0].copy()
    for branch in new_rows[1:]:
        stacked = exp.union(stacked, branch.copy(), distinct=False)
    keeper.union.replace(stacked)
    if keeper.rank is not None:
        keeper.rank.pop()
        keeper.select.set("where", None)
    if keeper.join is not None:
        keeper.select.set("joins", None)


def _without_unread_ctes(tree: exp.Expression) -> None:
    """Take out each CTE of a statement that nothing reads, last first, as one nothing reads
    may be the one thing reading another."""
    changed = True
    while changed:
        changed = False
        for cte in reversed(list(tree.find_all(exp.CTE))):
            if not _cte_readers(tree, cte):
                holder = cte.parent
                cte.pop()
                if isinstance(holder, exp.With) and not holder.expressions:
                    holder.pop()
                changed = True
                break


def _cte_readers(tree: exp.Expression, cte: exp.CTE) -> list[exp.Table]:
    """Each read of a CTE in a statement, outside the CTE itself."""
    name = cte.alias_or_name.lower()
    return [table for table in tree.find_all(exp.Table)
            if not table.db and table.name.lower() == name and not _is_within(table, cte)]


def _is_within(node: exp.Expression, holder: exp.Expression) -> bool:
    """Whether a node is inside another, by identity, not by the text they hold."""
    return any(parent is holder for parent in _parents(node))


def _parents(node: exp.Expression) -> list[exp.Expression]:
    """Each node a node is inside, nearest first."""
    found = []
    while node.parent is not None:
        node = node.parent
        found.append(node)
    return found


def _without_pass_throughs(tree: exp.Expression) -> exp.Expression:
    """A statement with each SELECT that only passes on, in order, every column of the one
    query it reads, a subquery or a CTE read once, made that query, until none is left."""
    changed = True
    while changed:
        changed = False
        ctes = _ctes_of(tree)
        for select in list(tree.find_all(exp.Select)):
            read = _query_read(select, ctes)
            if read is None or not _passes_on(select, read):
                continue
            source = select.args["from_"].this
            cte = ctes.get(source.name.lower()) if isinstance(source, exp.Table) else None
            if cte is not None and len(_cte_readers(tree, cte)) != 1:
                continue
            replacement = read.copy()
            own_with = select.args.get("with_")
            if own_with is not None:
                replacement.set("with_", own_with.copy())
            select.replace(replacement)
            if cte is not None:
                _without_unread_ctes(tree)
            changed = True
            break
    return tree


def _passes_on(select: exp.Select, read: exp.Expression) -> bool:
    """Whether a SELECT gives, in order and by the same names, exactly the columns of the
    query it reads, as they are, with nothing else: no join, WHERE, GROUP BY or other part."""
    if any(select.args.get(part) for part in ("joins", "where", "group", "having", "order",
                                              "limit", "distinct", "qualify")):
        return False
    if not isinstance(read, exp.Query):
        return False
    alias = select.args["from_"].this.alias_or_name
    outputs = select.expressions
    if not all(isinstance(each, exp.Column) and each.table in ("", alias) for each in outputs):
        return False
    return [each.name for each in outputs] == list(read.named_selects)



# --- Columns with no name (Toolbox 8.12, ticket 02) ------------------------------------------

# The name Hive gives a column its query leaves with no name: _c and its place, from 0.
UNNAMED_NAME = re.compile(r"_c\d+")


@dataclass(frozen=True)
class NamedColumn:
    """One column a query leaves with no name, a Decision of its table: its key, "_c1" for one
    the query gives itself, "run_counts._c1" for one a CTE or a sub-query gives, by its name;
    its expression, as the Hive wrote it; and the name proposed for it."""

    key: str
    expression: str
    name: str
    decision: str = ""


@dataclass
class ColumnsNamed:
    """A query's Hive with each column it left with no name named, and each read of one
    named again; each such column, as a NamedColumn; and each column the query itself gives
    that is named again, old name by new, such as {"_c1": "runs"}, for what names its
    columns, such as its table's file."""

    hive: str
    columns: list[NamedColumn]
    renamed: dict[str, str] = field(default_factory=dict)


def columns_named(hive: str, target: list[str] | None = None) -> ColumnsNamed:
    """Hive with each column its query leaves with no name named, which Hive would name _c0,
    _c1 and so on by its place: by a name proposed, from the function and the column it reads,
    such as sum_duration_mins, or, for the query's own columns, the column of `target`, the
    table it writes, at its place, as Hive fills a table by place. Each proposal is unique
    among the columns beside it. Each read of a column named so is named again. The SET lines
    before the query are kept as they are; Hive sqlglot can't read is given back as it is,
    with no column named."""
    settings, query = _settings_and_query(hive)
    try:
        trees = read_hive(query)
        if len(trees) != 1:
            return ColumnsNamed(hive, [])
        scopes = traverse_scope(trees[0])
    except sqlglot.errors.SqlglotError:
        return ColumnsNamed(hive, [])
    naming = _ColumnNaming({}, target)
    for scope in scopes:
        naming.name_in(scope)
    if not naming.changed:
        return ColumnsNamed(hive, naming.columns)
    return ColumnsNamed(settings + sql_text(trees[0]), naming.columns,
                        naming.own_renamed)


def _settings_and_query(hive: str) -> tuple[str, str]:
    """The SET lines at the top of Hive, each ending in ;, and the query after them."""
    settings = ""
    for line in hive.splitlines(keepends=True):
        if not line.upper().startswith("SET "):
            break
        settings += line
    return settings, hive[len(settings):]


def _add_column_decisions(whole: exp.Expression, converter: _Converter,
                          target: list[str] | None, earlier: dict[str, ConvertedQuery]
                          ) -> exp.Expression:
    """Name the file's columns on a copy. A reader uses the Decision in the source
    file, so changing that one line changes both tables on their next import."""
    result = converter.result
    tree = whole.copy()
    renamed = {}
    for full in result.tables:
        source = earlier.get(full)
        if not source or not source.renamed:
            continue
        renamed[full] = source.renamed
        database, short = split_table_name(full)
        module = converter.fresh(f"{short}_file")
        result.table_imports.append(f"from tables.{database} import {short} as {module}")
        for table in tree.find_all(exp.Table):
            if _full_name(table, converter.database) == full:
                table.meta["output_names"] = {
                    name: f"{module}.{value}" for name, value in source.output_names.items()}
    naming = _ColumnNaming(renamed, target, table_file=True)
    for scope in traverse_scope(tree):
        naming.name_in(scope)
    result.name_decisions = naming.columns
    result.output_names = tree.meta.get("output_names", {})
    result.renamed = naming.own_renamed
    if result.renamed and target is None:
        result.output_order = [item.alias_or_name for item in tree.expressions]
    return tree


class _ColumnNaming:
    """Names the columns with no name of one query, scope by scope, the scopes a scope reads
    first, as columns_named says: `renamed` keeps each scope's columns named again, old name
    by new, by its query's id, for the scopes reading it, and `own_renamed` the query's own."""

    def __init__(self, tables: dict[str, dict[str, str]], target: list[str] | None, *,
                 table_file: bool = False) -> None:
        self.table_file = table_file
        self.tables = {table.lower(): renamed for table, renamed in tables.items()}
        self.target = target
        self.renamed: dict[int, dict[str, str]] = {}
        self.own_renamed: dict[str, str] = {}
        self.columns: list[NamedColumn] = []
        self.changed = False

    def name_in(self, scope: Scope) -> None:
        """Name each read of a column named again in one scope, then, for a query, a CTE or a
        sub-query in FROM, each column it gives with no name."""
        select = scope.expression
        if not isinstance(select, exp.Select):
            return
        items = list(select.expressions)
        was = [_hive_name(item, place) for place, item in enumerate(items)]
        shown = [item.copy() for item in items]
        self.rename_reads(scope)
        prefix = _key_prefix(scope)
        if prefix is None or any(_is_star(item) for item in items):
            return
        target = None
        if scope.is_root and self.target is not None and len(self.target) == len(items):
            target = self.target
        to_name = {place for place, item in enumerate(items)
                   if _is_to_be_named(item, was[place], target is not None)}
        renamed = _named_again(items, was, to_name)
        taken = {_hive_name(items[place], place).lower()
                 for place in range(len(items)) if place not in to_name}
        keys: set[str] = set()
        for place in sorted(to_name):
            key = prefix + was[place]
            if key in keys:
                # A column read as c._c1 beside a calculation at place 1: keyed by its place.
                key = f"{prefix}_c{place}"
            keys.add(key)
            renamed[was[place]] = self.name_output(items[place], place, key, shown[place],
                                                   target, taken)
        self.renamed[id(select)] = renamed
        if self.table_file:
            select.meta["output_names"] = {
                item.alias_or_name: item.meta["name_decision"] for item in select.expressions
                if "name_decision" in item.meta}
        if scope.is_root:
            self.own_renamed = renamed

    def rename_reads(self, scope: Scope) -> None:
        """Name again each column the scope reads that the scope or table it reads from named
        again."""
        for column in scope.columns:
            source = scope.sources.get(column.table)
            if self.table_file and not column.table:
                matches = [one for _, one in scope.selected_sources.values()
                           if column.name in self.renamed_of(one)]
                if len(matches) == 1:
                    source = matches[0]
            new = self.renamed_of(source).get(column.name)
            if new is None:
                continue
            column.set("this", exp.to_identifier(new))
            if self.table_file:
                table = source.expression if isinstance(source, Scope) else source
                decision = table.meta.get("output_names", {}).get(new)
                if decision:
                    column.meta["name_decision"] = decision
            self.changed = True

    def renamed_of(self, source: object) -> dict[str, str]:
        """The columns a scope reads from, a CTE, a sub-query or a table, has named again, old
        name by new."""
        if isinstance(source, Scope):
            return self.renamed.get(id(source.expression), {})
        if isinstance(source, exp.Table):
            return self.tables.get(f"{source.db}.{source.name}".lower(), {})
        return {}

    def name_output(self, item: exp.Expression, place: int, key: str, shown: exp.Expression,
                    target: list[str] | None, taken: set[str]) -> str:
        """Name one column a SELECT gives with no name, at `place`, by `key`, `shown` as the
        query wrote it, written as Hive, and add its name to `taken`, the names beside it:
        the name."""
        name = self.name_of(item, place, target, taken)
        taken.add(name.lower())
        alias = exp.alias_(item.copy(), name)
        decision = ""
        if self.table_file:
            decision = f"COLUMN_{len(self.columns) + 1}_NAME"
            alias.meta["name_decision"] = f"{decision} or {escaped_literal(name)}"
        self.columns.append(NamedColumn(key, sql_text(shown), name, decision))
        item.replace(alias)
        self.changed = True
        return name

    def name_of(self, item: exp.Expression, place: int, target: list[str] | None,
                taken: set[str]) -> str:
        """The name proposed for one column with no name, unique beside those in `taken`."""
        if target is not None:
            proposal = target[place]
        else:
            proposal = _proposed_name(item, place)
        name, number = proposal, 1
        while name.lower() in taken:
            number += 1
            name = f"{proposal}_{number}"
        return name


def _named_again(items: list[exp.Expression], was: list[str],
                 to_name: set[int]) -> dict[str, str]:
    """Each column a SELECT gives already named that a read named again, such as c._c1 now
    c.runs: old name, `was` holding each, by new."""
    renamed = {}
    for place, item in enumerate(items):
        name = _hive_name(item, place)
        if place not in to_name and name != was[place]:
            renamed[was[place]] = name
    return renamed


def _hive_name(item: exp.Expression, place: int) -> str:
    """The name Hive gives a column a SELECT gives at `place`: its alias, the name of the
    column it is, or else _c and its place."""
    if isinstance(item, exp.Alias):
        return item.alias
    if isinstance(item, exp.Column):
        return item.name
    return f"_c{place}"


def _is_to_be_named(item: exp.Expression, name: str, fills_by_place: bool) -> bool:
    """Whether a column a SELECT gives, named `name` by Hive, is one to name: a calculation
    with no alias; or, where the query fills a known table's columns by place, a column of a
    table it reads that has no name of its own, as its _c1."""
    if isinstance(item, exp.Alias):
        return False
    if isinstance(item, exp.Column):
        return fills_by_place and bool(UNNAMED_NAME.fullmatch(name))
    return True


def _key_prefix(scope: Scope) -> str | None:
    """What a key of a column a scope gives starts with: "" for the query's own; the name of a
    CTE or of a sub-query in FROM, and a dot; None for any other scope, such as one side of a
    UNION, whose columns aren't named."""
    if scope.is_root:
        return ""
    if scope.is_cte or scope.is_derived_table:
        return f"{scope.expression.parent.alias}."
    return None


def _proposed_name(item: exp.Expression, place: int) -> str:
    """The name proposed for a calculation with no name: its function and the columns it
    reads, at most two, such as sum_duration_mins or count_run_id; a function reading no
    column, such as a CASE of values alone, with its place, case_3; else the columns it reads,
    or column_ and its place."""
    while isinstance(item, (exp.Cast, exp.Paren)):
        item = item.this
    read = list(dict.fromkeys(column.name.lower() for column in item.find_all(exp.Column)))
    words = read[:2]
    if isinstance(item, exp.Func) and words:
        words = [_function_word(item), *words]
    elif isinstance(item, exp.Func):
        words = [_function_word(item), str(place)]
    name = re.sub(r"\W+", "_", "_".join(words)).strip("_")
    if not name or name[0].isdigit():
        return f"column_{place}"
    return name


def _function_word(function: exp.Func) -> str:
    """A function's name, as a name proposed for its column starts: sum, count, case, or the
    name of one sqlglot doesn't know, as written."""
    if isinstance(function, exp.Anonymous):
        return function.name.lower()
    return function.key
