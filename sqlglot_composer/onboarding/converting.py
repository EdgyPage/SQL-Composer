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
import decimal
import io
import keyword
import operator
import re
import tokenize
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

from ..core.describe import Description
from ..sql_builder.core.engine import sort_array_class
from ..sql_builder.core.hive_types import (
    NUMBER_RANKS, aggregate_type, calculated_type, common_type, hive_type_name, is_ordered,
    is_text_or_day, longest_text, stack_cuts, type_beside_a_typed_decimal,
    type_of_a_typed_decimal, type_with_its_sizes,
)
from ..core.script_tags import (
    TAG,
    misshapen_tag_line,
    readable_tags,
    tag_name,
    tag_pieces,
    tags_as_written,
    tags_in,
)
from ..sql_builder.core.shared import (
    HIVE_VARIABLE,
    OF_A_BARE_SET,
    QUOTED_OR_COMMENT,
    QUOTED_OR_COMMENT_IN_SET,
    counted,
    escaped_literal,
    hive_variables_in,
    in_words,
    name_with_namespace,
    python_literal,
    set_value_read_from,
    singular_or_plural,
    split_table_name,
    unchecked_expression_text,
    unset_variables_in,
    with_variables_filled_in,
    without_comments,
    without_quoted,
)
from ..unchecked import SHIPPED
from ..sql_builder.core.writing import (
    hive_name, hive_type_tree, name_in_hive, output_names, own_name, read_hive,
    replace_text_in_arithmetic, sql_text, star_reads, typed_hive, without_sqlglots_warning,
)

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
# How many digits of a number typed with a point a Python float holds, whatever they are.
_FLOATS_DIGITS = 15
# Why an ORDER BY that moves its NULLs stays Hive.
_NULLS_MOVED = "{nulls} puts its NULLs where no Toolbox function does"
# The arithmetic Python writes for the Toolbox, by the sqlglot operator it writes.
_BINARY = {exp.Add: "+", exp.Sub: "-", exp.Mul: "*", exp.Div: "/"}
# What each of those operators does in Python.
_WORKS_OUT = {exp.Add: operator.add, exp.Sub: operator.sub, exp.Mul: operator.mul,
              exp.Div: operator.truediv}
# Names the generated Python imports or defines, which a table's alias mustn't take.
SAVED_FUNCTIONS = {"create", "preview", "write", "rows", "converted", "session_settings"}
_TAKEN = {"ops", "mart", "query", "execute", "statement", "derived", "converted"}


class Unconvertible(Exception):
    """A piece of the Hive no Toolbox function writes yet; the message says what. It never
    reaches the user: a Conversion catches it and writes the piece as an Unchecked one, with a
    finding, so it isn't a refusal and needs no four parts."""


class CantBeWritten(Exception):
    """A statement sqlglot reads and can't write again as Hive, such as one with a
    NAMED_STRUCT; the message says what in it. A Conversion keeps it in its script's own words
    (OwnWords), so it never reaches the user, as Unconvertible doesn't."""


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


def cuts_text(node: exp.Cast) -> bool:
    """Whether a CAST is to CHAR(n) or VARCHAR(n), which cuts a longer value to n letters."""
    return node.to.is_type("char", "varchar") and bool(node.to.expressions)


def is_typed_decimal(node: exp.Expression) -> bool:
    """Whether `node` is a number typed with a point, such as 0.07: a DECIMAL to Hive, which
    works with it exactly, and a float to Python, which doesn't."""
    return (isinstance(node, exp.Literal) and not node.is_string
            and re.fullmatch(r"\d*\.\d*", node.this) is not None)


def is_not_a_float(node: exp.Expression) -> bool:
    """Whether `node` is a number typed with a point that a Python float would write as another:
    its digits are more than one holds, or it is so small that Python writes it as 1e-05, a
    DOUBLE to Hive."""
    return is_typed_decimal(node) and (len(node.this.replace(".", "")) > _FLOATS_DIGITS
                                       or "e" in repr(float(node.this)))


def python_of_literal(node: exp.Expression) -> str | None:
    """A Hive literal as a Python one, or None if it isn't a plain string or number, or is a
    number Python would write as another."""
    if (isinstance(node, exp.Neg) and isinstance(node.this, exp.Literal)
            and not node.this.is_string):
        value = python_of_literal(node.this)
        return None if value is None else f"-{value}"
    if isinstance(node, exp.Literal):
        if node.is_string:
            return python_literal(node.this)
        if node.is_int:
            return str(int(node.this))  # 01, which Hive reads as 1 and Python as an error
        return None if is_not_a_float(node) else node.this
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


def works_out_decimals(node: exp.Expression) -> bool:
    """Whether `node` is a +, -, * or / of values alone, one of them typed with a point, as
    1 - 0.07."""
    return (isinstance(node, tuple(_BINARY)) and _is_values_alone(node)
            and any(is_typed_decimal(part) for part in node.walk()))


def keeps_repeats(node: exp.Expression) -> bool:
    """Whether `node` is EXCEPT ALL or INTERSECT ALL, which count each repeat of a row."""
    return isinstance(node, (exp.Except, exp.Intersect)) and node.args.get("distinct") is False


def value_worked_out(node: exp.Expression) -> tuple[float, decimal.Decimal] | None:
    """What a calculation of typed numbers alone (works_out_decimals) gives in Python's floats,
    and exactly; None where it holds a text, which Hive reads as a DOUBLE as Python does, or
    divides by 0."""
    if isinstance(node, exp.Paren):
        return value_worked_out(node.this)
    if isinstance(node, exp.Neg):
        found = value_worked_out(node.this)
        return None if found is None else (-found[0], -found[1])
    if isinstance(node, exp.Literal):
        return None if node.is_string else (float(node.this), decimal.Decimal(node.this))
    works = _WORKS_OUT.get(type(node))
    sides = [value_worked_out(side) for side in (node.this, node.expression)] if works else []
    if not sides or None in sides:
        return None
    left, right = sides
    try:
        return works(left[0], right[0]), works(left[1], right[1])
    except ArithmeticError:
        return None


def stops_at_its_row(node: exp.Window) -> bool:
    """Whether `node` is LAST_VALUE(x) OVER (... ORDER BY y) with no frame: Hive's frame then
    ends at the row itself, so the last value is that row's own."""
    return (isinstance(node.this, exp.LastValue) and node.args.get("order") is not None
            and node.args.get("spec") is None)


def _conditions_of_case(node: exp.Case) -> list[tuple[exp.Expression, exp.Expression]]:
    """Each WHEN of a CASE as its condition and what it gives: CASE x WHEN 1 THEN ... says the
    same as CASE WHEN x = 1 THEN ..."""
    return [(exp.EQ(this=node.this.copy(), expression=branch.this.copy())
             if node.this is not None else branch.this, branch.args["true"])
            for branch in node.args.get("ifs") or []]


def is_a_lookup(node: exp.Case) -> bool:
    """Whether a CASE looks the plain values of one column up, each giving a plain value."""
    keyed = _conditions_of_case(node)
    return (all(isinstance(compared, exp.EQ) and python_of_literal(compared.expression)
                and python_of_literal(then) for compared, then in keyed)
            and (node.this is not None or len(keyed) > 1)
            and len({sql_text(compared.this) for compared, _ in keyed}) == 1)


def whens_by_value(node: exp.Case) -> dict[object, list[tuple[exp.Expression, exp.Expression]]]:
    """The WHENs of a CASE that is_a_lookup, each as its value and what it gives, by the value
    as Python has it, in order: 1 and 1.0 are one value, to Python as to Hive."""
    found: dict[object, list[tuple[exp.Expression, exp.Expression]]] = {}
    for compared, then in _conditions_of_case(node):
        value = ast.literal_eval(python_of_literal(compared.expression))
        found.setdefault(value, []).append((compared.expression, then))
    return found


def nulls_moved(node: exp.Ordered) -> str:
    """NULLS FIRST or NULLS LAST where one part of an ORDER BY moves its NULLs from where Hive
    puts them, first going up and last going down; "" where it doesn't."""
    first = bool(node.args.get("nulls_first"))
    if first != bool(node.args.get("desc")):
        return ""
    return "NULLS FIRST" if first else "NULLS LAST"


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


def _counts_rows(node: exp.Expression) -> bool:
    """Whether `node` is SUM(CASE WHEN c THEN 1 END), the number of rows where c holds."""
    inner = node.this
    return (isinstance(node, exp.Sum) and isinstance(inner, exp.Case) and not inner.this
            and not inner.args.get("default") and len(inner.args.get("ifs") or []) == 1
            and python_of_literal(inner.args["ifs"][0].args["true"]) == "1")


def sums_written_as_counts(query: exp.Expression) -> list[str]:
    """Each SUM of a query, as Hive, that a Conversion writes as a count of rows, which gives 0
    where the SUM gives NULL, for a group where its condition keeps no row."""
    return [sql_text(node) for node in query.find_all(exp.Sum)
            if _counts_rows(node) and not _is_filled_with_zero(node)]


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


def is_star(item: exp.Expression) -> bool:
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
            having = self.having_written_out(node, scope)
            clauses.append(f"{self.use('HAVING')}({self.conditions(having, scope)})")
        if node.args.get("order"):
            clauses.append(self.order(node.args["order"], scope, outputs))
        if node.args.get("limit"):
            limit = node.args["limit"].expression
            if not isinstance(limit, exp.Literal) or not limit.is_int:
                raise Unconvertible("LIMIT needs a whole number of rows")
            clauses.append(f"{self.use('LIMIT')}({limit.this})")
        return clauses

    def having_written_out(self, node: exp.Select, scope: dict[str, _Source]
                           ) -> exp.Expression:
        """A SELECT's HAVING, each name of the SELECT's own in it, as total in HAVING total > 5,
        written as the calculation it names: HAVING(...) takes a column of a table."""
        having = exp.Having(this=node.args["having"].this.copy())
        if any(source.columns is None for source in scope.values()):
            return having.this
        columns: set[str] = set()
        for source in scope.values():
            columns.update(source.columns)
        named = {item.alias: item.this for item in node.expressions
                 if isinstance(item, exp.Alias) and item.alias not in columns}
        for column in list(having.find_all(exp.Column)):
            if not column.table and column.name in named:
                written = named[column.name].copy()
                column.replace(exp.paren(written) if isinstance(written, exp.Binary)
                               else written)
                self.note_finding(node.args["having"], "changed", f"HAVING reads "
                                  f"{column.name}, a name the SELECT gives, as the "
                                  "calculation it names")
        return having.this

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
        if keeps_repeats(node):
            raise Unconvertible(f"{name} ALL, which counts a row given twice as two, and no "
                                "Stack does")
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
            if is_star(item):
                found += self.star(node, item, scope)
                continue
            name = _own_name(item)
            inner = item.this if isinstance(item, exp.Alias) else item
            if _is_values_alone(inner) or isinstance(inner, exp.Null):
                value = self.unchecked(
                    inner, scope, "unchecked_column",
                    "no Toolbox function gives a plain value as a column yet")
            else:
                value = self.column_or_unchecked(inner, scope)
            if isinstance(item, exp.Alias) or not isinstance(inner, exp.Column):
                name = _hive_name(item, number)
                alias = item.meta.get("name_decision", python_literal(name))
                value = f"{self.use('AS')}({value}, {alias})"
            found.append((value, name))
        return found

    def star(self, node: exp.Select, item: exp.Expression, scope: dict[str, _Source]
             ) -> list[tuple[str, str]]:
        """The * or t.* of a SELECT, `node`: every column of the tables it names, through
        all_columns, and a finding saying which columns, since the Toolbox writes each one."""
        table = item.table if isinstance(item, exp.Column) else ""
        if table and table not in scope:
            raise Unconvertible(f"{table}.*, whose table the query doesn't read")
        found = []
        for alias in [table] if table else [read.alias_or_name for read in star_reads(node)]:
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
            if is_star(item):
                columns = self.star_columns(node, item.table if isinstance(item, exp.Column)
                                            else "")
                if columns is None:
                    return None
                names += columns
                continue
            names.append(_hive_name(item, number))
        return names

    def star_columns(self, node: exp.Select, table: str) -> list[str] | None:
        """The columns a * of `table`, or of every table when it is "", gives in `node`, or
        None when one of them isn't known."""
        names: list[str] = []
        for read in star_reads(node):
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
        for view in node.args.get("laterals") or []:
            columns = [column.name for column in view.args["alias"].columns]
            if table in ("", view.alias):
                if not columns:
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
        """A calculation in round brackets, kept in them: in the text of an Unchecked
        expression where it stays Hive, as Python drops the brackets round a call."""
        try:
            return f"({self.value(node.this, scope)})"
        except Unconvertible as why:
            return self.unchecked(node, scope, "unchecked_column", str(why))

    def null(self, node: exp.Null, scope: dict[str, _Source]) -> str:
        """NULL, which is Python's None."""
        return "None"

    def arithmetic(self, node: exp.Expression, scope: dict[str, _Source]) -> str:
        """+, -, * or /, written in Python as in Hive. Where it is of values alone, each text
        is written as the number Hive 3 reads it as (replace_text_in_arithmetic), so Python
        works it out as Hive does: '3' + 1 is 3.0 + 1, 4.0, where Python's own + would stop,
        and '1' + '2' is 1.0 + 2.0, 3.0, where it would join them into '12'. One with a number
        typed with a point stays Hive, as Python's 1 - 0.07 is 0.9299999999999999."""
        if _is_values_alone(node):
            if works_out_decimals(node):
                raise Unconvertible("Hive works out a number typed with a point exactly, and "
                                    "Python doesn't")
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
            if _counts_rows(node):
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
        default = node.args.get("default")
        otherwise = f", otherwise={self.column_or_unchecked(default, scope)}" if default else ""
        keyed = _conditions_of_case(node)
        if is_a_lookup(node):
            return self.mapped(keyed[0][0].this, otherwise, node, scope)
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

    def mapped(self, column: exp.Expression, otherwise: str, node: exp.Case,
               scope: dict[str, _Source]) -> str:
        """A CASE comparing one `column` with plain values, each giving a plain value:
        mapped(column, A_NAMED_DICT). Of a value it names twice, Hive takes the first WHEN, and
        a dict the last, so only the first is written."""
        pairs = [f"{python_of_literal(whens[0][0])}: {python_of_literal(whens[0][1])}"
                 for whens in whens_by_value(node).values()]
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
            if stops_at_its_row(node):
                raise Unconvertible("LAST_VALUE with an ORDER BY and no ROWS stops at the row "
                                    "itself, where last_value(...) reads the whole group")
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
            if nulls_moved(ordered):
                if node.parent.args.get("limit") is not None:
                    raise Unconvertible(_NULLS_MOVED.format(nulls=nulls_moved(ordered)))
                self.note_finding(ordered, "dropped", f"{nulls_moved(ordered)} is dropped: "
                                  "with no LIMIT, it changes no row the query gives")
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
        if nulls_moved(node):
            raise Unconvertible(_NULLS_MOVED.format(nulls=nulls_moved(node)))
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
# The mark a Conversion leaves on each opt-out it adds, for you to decide, and what it has you
# check, by the opt-out's keyword.
CONVERSION_MARK = "# CONVERSION: {keyword}=True: check {what}"
WHAT_TO_CHECK = {
    "adds_up": "that adding these values up makes sense",
    "keeps_only_matches": "that rows with no match should be left out",
    "many_matches": "that a row which matches several here should be repeated",
    "reads_all_partitions": "that it should read every Partition",
    "reads_whole_table": "that each write should read the whole table",
    "returns_all_rows": "that it should give every row, with no LIMIT",
    "sorts_everything": "that it should sort every row, with no LIMIT",
    "unproven_key": "that no two rows have the same Key",
}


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
        mark = indent + CONVERSION_MARK.format(
            keyword=keyword_, what=WHAT_TO_CHECK[keyword_]) + "\n"
        what_was_added = f"{call}({first}, {keyword_}=True)"
        return added[:line_start] + mark + added[line_start:], what_was_added
    return None


def _starts_with_zero(value: exp.Expression) -> bool:
    """Whether a PARTITION(...) gives a value such as 01: hour=01 names the Partition 01, where
    a SELECT's 01 is the number 1."""
    return isinstance(value, exp.Literal) and re.fullmatch(r"0\d+", value.this) is not None


def _as_a_column(name: str, value: exp.Expression) -> exp.Expression:
    """The value an INSERT's PARTITION(...) gives a column, as its SELECT would give it."""
    given = exp.Literal.string(value.this) if _starts_with_zero(value) else value.copy()
    return exp.alias_(given, name_in_hive(name))


def _partition_given(name: str, value: exp.Expression, settings: dict[str, str]) -> str:
    """The Python of the value an INSERT's PARTITION(...) gives the column `name`: a literal's,
    or a bare Script tag's, its TAGS entry through script_tag, as a bare tag stands anywhere
    else. Refused for anything else, a bare variable with where to write its quotes, given
    what the SET lines, `settings`, give it."""
    if isinstance(value, exp.Column) and tag_name(value.name) is not None:
        return f"script_tag(TAGS[{python_literal(tag_name(value.name))}])"
    python = python_of_literal(value)
    if _starts_with_zero(value):
        python = python_literal(value.this)
    if python is None and isinstance(value, exp.Parameter):
        variable = sql_text(value)
        key = variable.strip("${}")
        given = settings.get(key, "'2026-09-24'").strip("'\"")
        raise ConversionRefused(
            f"its PARTITION gives {name} the value {variable}, with no quotes around it",
            fix=f"In a copy of the script, write SET {key}={given}, its value with no quotes. "
            f"Write the quotes around the variable instead, '{variable}', in each place that "
            "reads it. Then convert the copy")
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
            result.static_partition[name] = _partition_given(name, part.expression,
                                                             result.settings)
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
    if not gives_one_each(query, names):
        raise ConversionRefused(f"its INSERT lists the columns {', '.join(names)}, and its "
                                "query doesn't give one column for each")
    _name_by_place(query, names, text, always=True)
    return query


def selects_stacked(query: exp.Expression) -> list[exp.Select]:
    """Each SELECT a query's rows come from: the one it is, or each branch of its UNION,
    INTERSECT or EXCEPT, in order, their brackets taken off. [] for any other query."""
    if isinstance(query, exp.Subquery):
        return selects_stacked(query.this)
    if isinstance(query, exp.SetOperation):
        return selects_stacked(query.this) + selects_stacked(query.expression)
    return [query] if isinstance(query, exp.Select) else []


def one_insert(hive: str) -> exp.Insert | None:
    """The one INSERT of Hive, whatever SET lines stand before it."""
    found = [tree for tree in trees_of(hive) if isinstance(tree, exp.Insert)]
    return found[0] if len(found) == 1 else None


def selects_saved(insert: exp.Insert) -> list[exp.Select]:
    """Each SELECT whose rows an INSERT saves. An older write() may save them through a CTE,
    `converted`, that holds the whole query."""
    query = insert.expression
    if isinstance(query, exp.Select):
        read = query.args["from_"].this if query.args.get("from_") else None
        with_ = insert.args.get("with_") or query.args.get("with_")
        for cte in with_.expressions if with_ is not None else []:
            if cte.alias == "converted" and isinstance(read, exp.Table) and (
                    read.name == cte.alias):
                query = cte.this
    return selects_stacked(query)


def sources_read(select: exp.Select) -> list[exp.Expression]:
    """What a SELECT reads, its FROM first, then each JOIN."""
    from_ = select.args.get("from_")
    joins = select.args.get("joins") or []
    return [each.this for each in [from_, *joins] if each is not None]


def tables_read(insert: exp.Insert) -> set[str]:
    """Each table an INSERT reads, by its full name."""
    target = target_of(insert)
    return {full_table_name(table, "default")
            for table in tables_named(insert) if table is not target}


# What leaves out or adds up some of the rows a SELECT reads.
_PICKS_ROWS = ("where", "group", "having", "qualify", "distinct", "limit", "offset", "joins",
               "laterals")


def is_a_copy_of(hive: str, table: str, original: str) -> bool:
    """Whether Hive puts every row of `original` in place of the rows of `table`, its columns as
    they are, or NULL in one it hasn't got."""
    try:
        insert = one_insert(hive)
    except (ConversionRefused, sqlglot.errors.SqlglotError):  # Your own Hive, unread.
        return False
    if insert is None or not insert.args.get("overwrite") or static_values(insert):
        return False
    selects = selects_saved(insert)
    if (full_table_name(target_of(insert), "default") != table.lower()
            or tables_read(insert) != {original.lower()} or len(selects) != 1):
        return False
    [select] = selects
    for item in select.expressions:
        value = item.unalias()
        is_null = isinstance(value, exp.Cast) and isinstance(value.this, exp.Null)
        if not isinstance(value, exp.Column) and not is_null:
            return False
    return not any(select.args.get(part) for part in _PICKS_ROWS)


def what_is_saved(hive: str) -> object:
    """What tells one INSERT from another, however each is laid out: its table, its Partition
    and each SELECT it saves, a `converted` CTE round the whole query left out, each source
    named by its place, and an alias that is its column's own name left out."""
    insert = one_insert(hive)
    if insert is None:
        return " ".join(hive.split())
    # The table holds its PARTITION(...).
    parts = [target_of(insert), *map(_with_sources_by_place, selects_saved(insert))]
    for part in parts:
        for name in part.find_all(exp.Identifier):
            name.set("quoted", False)
            name.set("this", name.this.lower())
    return bool(insert.args.get("overwrite")), [sql_text(part) for part in parts]


def _name_of_source(place: int) -> str:
    return f"source_{place}"


def _with_sources_by_place(saved: exp.Select) -> exp.Select:
    """A SELECT with each source of it, and of each query in it, named by its place, and each
    column by its source."""
    query = saved.copy()
    places = {}
    for select in query.find_all(exp.Select):
        sources = sources_read(select)
        places[id(select)] = {each.alias_or_name.lower(): _name_of_source(place)
                              for place, each in enumerate(sources)}
        for each, name in zip(sources, map(_name_of_source, range(len(sources)))):
            each.set("alias", exp.TableAlias(this=exp.to_identifier(name)))
    for column in list(query.find_all(exp.Column)):
        within = column.find_ancestor(exp.Select)
        own = places.get(id(within), {})
        named = column.table.lower()
        if not named and len(own) == 1:
            column.set("table", exp.to_identifier(next(iter(own.values()))))
        while named and within is not None:
            if named in places[id(within)]:
                column.set("table", exp.to_identifier(places[id(within)][named]))
                break
            within = within.find_ancestor(exp.Select)
    for item in list(query.find_all(exp.Alias)):
        if isinstance(item.this, exp.Column) and item.alias.lower() == item.this.name.lower():
            item.replace(item.this)
    return query


def always_gives_a_row(select: exp.Select) -> bool:
    """Whether a SELECT gives a row whatever its tables hold: one of aggregates alone, with no
    GROUP BY, HAVING or LIMIT, or one that reads no table."""
    if any(select.args.get(part) for part in ("group", "having", "limit", "offset", "qualify",
                                              "laterals")):
        return False
    if select.args.get("from_") is None:
        return select.args.get("where") is None
    for item in select.expressions:
        for found in item.find_all(exp.AggFunc):
            if found.find_ancestor(exp.Window, exp.Select) is select:
                return True
    return False


def gives_one_each(query: exp.Expression, names: list[str]) -> bool:
    """Whether each SELECT of a query gives one column for each of `names`, with no star."""
    selects = selects_stacked(query)
    for select in selects:
        if (len(select.expressions) != len(names)
                or any(is_star(item) for item in select.expressions)):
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
    selects = selects_stacked(query)
    for union in _unions_over(query, selects):
        # An ORDER BY after a UNION sorts by the names its first branch gives.
        first_names = names_given_by(selects_stacked(union)[0])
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


def names_given_by(select: exp.Select) -> list[str]:
    """The name each column of a SELECT gives itself, in small letters, "" for none: its
    alias, or the name of the column or the struct's field it is. A CAST or a value typed in
    has none."""
    return [_own_name(item).lower() for item in select.expressions]


def _name_select_by_place(select: exp.Select, names: list[str], text: str,
                          always: bool) -> None:
    """Name one SELECT's columns as _name_by_place does."""
    items = [item.unalias() for item in select.expressions]
    was = names_given_by(select)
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


# The clauses that sort a query's rows or spread them over Hive's workers.
_SORTS = ("order", "sort", "cluster", "distribute")


def _sort_by_new_names(query: exp.Expression, was: list[str], names: list[str],
                       text: str, always: bool) -> None:
    """Have what sorts or spreads a query's rows read each column by its new name, and, with
    `always`, by its name for its number in ORDER BY. A number in DISTRIBUTE BY or CLUSTER BY
    follows its column where one moves (_have_numbers_follow)."""
    by_name = {old: exp.column(name_in_hive(new)) for old, new in zip(was, names, strict=True)
               if old and _is_renamed(old, new, always)}
    order = query.args.get("order")
    for clause in _SORTS:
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
    selects = selects_stacked(query)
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


def trees_of(text: str, script: str = "", first_line: int = 1) -> list[exp.Expression]:
    """Hive someone else wrote, read by sqlglot as read_hive reads it, but each bare Script
    tag read as a name in backticks. Refused where text starts as a tag does but isn't one, or
    a tag stands where no value goes, naming its line: counted from `first_line`, the line the
    text starts on in `script`, when given."""
    _check_each_tag_is_whole(text, script, first_line)
    readable = readable_tags(text)
    with without_sqlglots_warning():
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


def _check_each_tag_is_whole(text: str, script: str = "", first_line: int = 1) -> None:
    """Refuse Hive text where text starts as a Script tag does but isn't one."""
    misshapen = misshapen_tag_line(text)
    if misshapen is not None:
        raise ConversionRefused(
            f"{_line_named(script, first_line + misshapen - 1)} has text starting <PARM that "
            'isn\'t a Script tag as a Conversion reads one: <PARM="NAME"/>, NAME in double '
            'quotes, closed by "/>"')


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
    _check_each_tag_is_whole(text)
    try:
        queries = trees_of(_without_set_lines(text))
    except sqlglot.errors.ParseError as error:
        # sqlglot 30.19.0, the bottom of the range, can't read Hive's FROM ... INSERT ...
        # INSERT, which 30.23.0 reads as one MultitableInserts.
        targets = re.findall(r"\bINSERT\s+(?:OVERWRITE|INTO)\s+(?:TABLE\s+)?([\w.`]+)", text,
                             re.IGNORECASE)
        if re.match(r"\s*FROM\b", text, re.IGNORECASE) and len(targets) > 1:
            raise ConversionRefused(_SEVERAL_INSERTS.format(
                count=len(targets), targets=", ".join(targets))) from error
        raise ConversionRefused(f"sqlglot can't read it as Hive: {error}") from error
    _keep_settings(text, result, table_file)
    if len(queries) != 1:
        raise ConversionRefused(f"it holds {len(queries)} statements, where one query "
                                "goes")
    return queries[0]


def setting_given(line: str) -> tuple[str, str] | None:
    """A SET line's name, with the namespace the line writes, and its value, as its own text
    but with no comment after it; None for any other Hive."""
    found = re.match(r"\s*SET\s+([^=]*)=?(.*)", line, re.IGNORECASE | re.DOTALL)
    if found is None:
        return None
    return found[1].strip(), set_value_read_from(found[2])


def variable_set(line: str) -> tuple[str, str] | None:
    """The variable a SET line gives a value, by its namespace and name, and the value as the
    line writes it; None for any other Hive, and for SET name;, which only shows its value."""
    setting = setting_given(line)
    if setting is None or "=" not in line:
        return None
    return name_with_namespace(setting[0], OF_A_BARE_SET), setting[1]


def _variables_in_quotes(text: str) -> set[str]:
    """Each variable Hive reads inside quotes, by its namespace and name, and each one the SET
    line of such a variable reads."""
    found: set[str] = set()
    settings = []
    for _, piece in split_statements(text):
        setting = variable_set(piece)
        if setting is not None:
            settings.append(setting)
            continue
        for part in QUOTED_OR_COMMENT.finditer(piece):
            if part[0][0] in "'\"":
                found |= hive_variables_in(part[0]).keys()
    for name, value in reversed(settings):
        if name in found:
            found |= hive_variables_in(value).keys()
    return found


def _keep_settings(text: str, result: ConvertedQuery, table_file: bool) -> None:
    """Keep each SET line's value as the line writes it, including its tags. SET name; alone
    only shows a value, so it is left out."""
    sets = [(number, piece) for number, piece in split_statements(text)
            if variable_set(piece) is not None]
    if not sets:
        return
    result.settings.update(settings_kept([piece for _, piece in sets]))
    in_quotes = _variables_in_quotes(text)
    for _, line in sets if table_file else []:
        # A SET value goes where its variable stands, so quotes around that are the tag's too.
        variable, _ = variable_set(line)
        for tag in tags_in(line):
            result.note_tag(tag.name, tag.quoted or variable in in_quotes)
    are_kept = singular_or_plural(len(sets), "SET line is", f"{len(sets)} SET lines are")
    result.findings.append(Finding(
        sets[0][0], "settings", f"its {are_kept} the Session settings HIVE_SETTINGS, which "
        "session_settings() gives"))


def settings_kept(lines: list[str]) -> dict[str, str]:
    """What SET lines give, each name with its value, as one dict can hold it: a variable set
    twice has its last value, and what read it between the two has its first one written in,
    as Hive gives b the 1 in SET a=1; SET b=${hiveconf:a}; SET a=2."""
    kept: dict[str, str] = {}
    for line in lines:
        name, value = setting_given(line)
        variable, _ = variable_set(line)
        earlier = [each for each in kept
                   if name_with_namespace(each, OF_A_BARE_SET) == variable]
        if any(kept[each] != value for each in earlier):
            before = {variable: kept.pop(each) for each in earlier}
            kept = {each: with_variables_filled_in(was, before) for each, was in kept.items()}
            value = with_variables_filled_in(value, before)
        kept[name] = value
    return kept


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
                  keep_because: str = "", own_words: str = "") -> ConvertedQuery:
    """Read one Hive query and give back the Python that builds it again.

    `columns_of` gives a table's columns, by "db.table", from its Table reference, or None when
    there is none; `database` is the one a table named without one is in. SET lines become the
    query's Session settings; an INSERT ... SELECT keeps its SELECT, and its PARTITION(...)
    columns are noted. A script of several queries is refused: a batch, which convert takes,
    reads it. With saved_table, the logic imports sources by their own files under tables/
    and a self-read uses the Saved table in the same file. Earlier tables in the same
    script may have named columns the query still reads as _c1. Given `keep_because`, why the
    Toolbox refused the Python, the whole query is kept as an Unchecked statement: as
    `own_words` has it, where given, else as sqlglot writes it.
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
    _convert_clauses(converter, whole, target, earlier or {}, keep_because, own_words)
    if result.kept_whole and saved_table and "*" in (columns_of(saved_table) or []):
        raise ConversionRefused(
            f"the query of {saved_table} is kept as Hive, and nothing says which columns its * "
            "gives, or in what order", what=_NO_COLUMNS_OF_A_STAR,
            fix="In a copy of the script, list the columns it gives in place of the *, each "
            "after its table's name, such as r.job_id. Then convert the copy")
    fills_from_rows = set(result.partition_columns) - result.static_partition.keys()
    if result.kept_whole and fills_from_rows and saved_table is not None:
        # In strict mode, its default, Hive refuses a PARTITION(dt) with no value given. write()
        # sends these for a Statement, never for an Unchecked one. A script whose writes each
        # fix one day needs neither, but its writes stacked in one write() do.
        result.settings.update(SHIPPED["dynamic_partitions"])
    if result.settings and saved_table is None:
        result.constants.insert(0, ("HIVE_SETTINGS", _settings_dict(result.settings)))
    return result


def _convert_clauses(converter: _Converter, whole: exp.Expression, target: list[str] | None,
                     earlier: dict[str, ConvertedQuery], keep_because: str, own_words: str
                     ) -> None:
    """Convert the query and its CTEs together, keeping the original if any part fails, or if
    `keep_because` says why it must stay Hive: `own_words`, where given."""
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
        original = own_words or sql_text(whole)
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
        _keep_settings(settings, result, table_file=True)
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
# The note of each INSERT of a FROM with several, which all read the tables as they were.
ONE_FROM = "was one target of a FROM with several INSERTs"
TRUNCATED = "nothing: the write after it replaces every row"
PARTITIONED = "nothing: write() adds each Partition it writes"
PARTITION_DROPPED = "nothing: write() replaces each Partition it fills"
PASSED_OVER = "nothing: it writes no rows"
DELETED = "nothing: write() replaces each Partition it fills, with the rows DELETE leaves"
PROPERTIES_SET = "nothing: the Saved table's properties= gives them"
RENAMED = "nothing: the Saved table has this name from the start"
# Statements that change no table's rows, which not every sqlglot reads.
_READ_PAST = re.compile(r"\s*(ADD\s+(?:JAR|FILE|ARCHIVE)S?|CREATE\s+(?:DATABASE|SCHEMA)"
                        r"|DESC(?:RIBE)?)\b", re.IGNORECASE)
# An INSERT that fills a Partition only where the table hasn't it.
_ONLY_IF_NOT_THERE = re.compile(
    r"\bPARTITION\s*\([^)]*\)(?P<condition>\s*IF\s+NOT\s+EXISTS)\b", re.IGNORECASE)
# A name a variable gives a part of, such as ${hivevar:src}.orders or sales_${env}, or all of,
# after a word a table's or a Database's name follows.
_WORD_WITH_A_VARIABLE = re.compile(
    r"(?P<before>\b(?:FROM|JOIN|INTO|TABLE|VIEW|EXISTS|USE)\s+)?"
    r"(?P<word>(?:[\w`.]|\$\{[^{}]+\})*\$\{[^{}]+\}(?:[\w`.]|\$\{[^{}]+\})*)",
    re.IGNORECASE)
# What a table a write reads holds in its tree's meta: the id of the statement that read it,
# where that write's query was folded into another; and whether it is read as it was before the
# batch.
READ_AT = "read_at"
AS_IT_WAS = "as_it_was"
# Whether script_events.py has worked out where that read finds its rows.
SETTLED = "settled"
# What a query folded into a statement that reads its table holds in its tree's meta: the type
# of each column of that table, which cut each value saved there.
_CUT_TO = "cut_to"


@dataclass(frozen=True)
class NewestVersion:
    """A write convert found keeps, for each Key, the row with the highest Version column, a
    Newest-version write (Toolbox 8.11, ticket 03): the Key's columns and the Version column,
    by the names its rows give them, and how its script did it, for the proposal's why."""

    key: list[str]
    version: str
    why: str


@dataclass(eq=False)
class BatchStatement:
    """One statement of a batch: the script it is in and its line there, its Hive as written,
    sqlglot's tree of it (None when sqlglot can't read it), its kind, the table it creates or
    writes, as db.table, the tables it reads, and a note, such as that it was a view. Each is
    equal to itself alone, as a script may hold the same Hive twice."""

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
    # Its tree with the rows the table holds, while `tree` is a Newest-version write's.
    tree_with_history: exp.Expression | None = None
    # What the target's .original.hql holds where the script's text wouldn't do alone: one
    # INSERT of a shared FROM, with that FROM and WITH; a statement after a USE, its tables
    # named with their Database; or a CREATE ... LIKE, with the columns it takes.
    hive_alone: str | None = None
    # Whether it only leaves the state the script's next run reads, so write() leaves it out.
    is_for_next_run: bool = False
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


# What may stand before a statement's first word: blanks and comments.
_BEFORE_A_STATEMENT = re.compile(r"(?:\s|--[^\n]*|/\*[\s\S]*?(?:\*/|\Z))*")
# The ; that ends a statement: one in quoted text or a comment is matched with it first. In a
# SET line the /* of a folder, such as /data/*/part, starts no comment.
_END_OF_STATEMENT = re.compile(rf"{QUOTED_OR_COMMENT.pattern}|(?P<end>;)")
_STARTS_A_SET_LINE = re.compile(r"SET\s", re.IGNORECASE)
_END_OF_A_SET_LINE = re.compile(rf"{QUOTED_OR_COMMENT_IN_SET.pattern}|(?P<end>;)")


def split_statements(text: str) -> list[tuple[int, str]]:
    """Each statement of a script, with the line it starts on: the text between semicolons
    that aren't inside quotes or a comment, from its first word, empty ones left out."""
    return [(text.count("\n", 0, first) + 1, text[first:end].strip())
            for first, end in _places_of_statements(text)]


def _places_of_statements(text: str) -> list[tuple[int, int]]:
    """Where each statement of a script starts, at its first word, and where it ends, at its ;
    or the text's end."""
    places, start = [], 0
    while start < len(text):
        first, end = _BEFORE_A_STATEMENT.match(text, start).end(), len(text)
        is_a_set_line = _STARTS_A_SET_LINE.match(text, first) is not None
        ending = _END_OF_A_SET_LINE if is_a_set_line else _END_OF_STATEMENT
        for found in ending.finditer(text, first):
            if found["end"]:
                end = found.start()
                break
        if first < end:
            places.append((first, end))
        start = end + 1
    return places


def _without_set_lines(text: str) -> str:
    """Hive text with each letter of its SET lines, and the ; after each, made a space, so every
    other keeps its place: sqlglot reads the /* of a folder in one as a comment's."""
    for first, end in _places_of_statements(text):
        if setting_given(text[first:end]) is not None:
            blank = re.sub(r"[^\n]", " ", text[first:end + 1])
            text = text[:first] + blank + text[end + 1:]
    return text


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
    `described` gives a table as DESCRIBE does, for an INSERT whose table no script creates.
    After a USE, a table named without its database is in the one it names."""
    statements: list[BatchStatement] = []
    for script, text in scripts:
        statements += _statements_of(script, text, database)
    _give_likes_their_columns(statements, database, described)
    for script, _ in scripts:
        _give_last_names(statements, script, database)
    _fill_tables_by_place(statements, described)
    _check_deletes(statements, described)
    queries = [each for each in statements if each.kind == QUERY]
    rest = [each for each in statements if each.kind != QUERY and not _writes_nothing(each)]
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
            each.reads = tables_it_reads(each.tree, None, database)
    return statements


def _statements_of(script: str, text: str, database: str) -> list[BatchStatement]:
    """Each statement of one script, a name its SET lines give a part of filled in."""
    statements = []
    in_use, given = database, {}
    for line, piece in split_statements(text):
        setting = variable_set(piece)
        if setting is not None:
            given[setting[0]] = with_variables_filled_in(setting[1], given)
        filled_in = piece
        if setting_given(piece) is None:
            filled_in = _with_names_filled_in(piece, given, f"{script} line {line}")
            filled_in = _filled_each_run(filled_in, script, line, statements, in_use, database)
        read = _read_statements(script, line, filled_in, in_use, database)
        for each in read:
            if filled_in != piece and each.hive_alone is None:
                each.hive_alone = filled_in
        statements += read
        if isinstance(read[0].tree, exp.Use):
            in_use = read[0].tree.this.name.lower()
    return statements


def _filled_each_run(hive: str, script: str, line: int, earlier: list[BatchStatement],
                     in_use: str, database: str) -> str:
    """An INSERT with no IF NOT EXISTS after its PARTITION(...), where the statements before it
    in its script, `earlier`, always take that Partition out, so each run fills it. Refused
    where the Partition may be there. Any other statement as it is."""
    found = _ONLY_IF_NOT_THERE.search(without_comments(hive))
    if found is None:
        return hive
    each_run = hive[:found.start("condition")] + hive[found.end("condition"):]
    insert = _read_statement(script, line, each_run, in_use, database)
    if insert.kind == INSERT and _has_no_partition_yet(insert, earlier):
        return each_run
    raise ConversionRefused(
        f"{script} line {line} fills its Partition IF NOT EXISTS, so only the first time. "
        "A table's write() replaces its Partition each time",
        what="can't write a Partition only if it isn't there",
        fix="In a copy of the script, take out IF NOT EXISTS, if a run again may replace "
        "the Partition. Then convert the copy")


def _has_no_partition_yet(insert: BatchStatement, earlier: list[BatchStatement]) -> bool:
    """Whether the statements before an INSERT drop its table, or the one Partition it fills,
    with nothing after that which may add the Partition again."""
    filled = static_partition(insert)
    # A SET line between the two may give the same variable another day.
    is_same_day = True
    for each in reversed(earlier):
        if each.table == insert.table and each.note == DROPPED:
            return True
        if each.table == insert.table and each.note == PARTITION_DROPPED:
            if is_same_day and any(dropped.items() <= filled.items()
                                   for dropped in _partitions_dropped(each)):
                return True
        elif each.kind == SETTING:
            is_same_day = False
        elif (each.kind == OTHER or each.note in (PARTITIONED, RENAMED)
              or (each.table == insert.table and each.kind in WRITES)):
            return False
    return False


def _partitions_dropped(statement: BatchStatement) -> list[dict[str, str]]:
    """Each PARTITION(...) an ALTER TABLE ... DROP PARTITION names by its values alone, as its
    columns and each value's Hive."""
    named = []
    for dropped in statement.tree.find_all(exp.DropPartition):
        for partition in dropped.expressions:
            conditions = partition.expressions
            if all(isinstance(each, exp.EQ) for each in conditions):
                named.append({each.this.name.lower(): sql_text(each.expression)
                              for each in conditions})
    return named


def _with_names_filled_in(hive: str, given: dict[str, str], where: str) -> str:
    """A statement with each variable that is a name, or part of one, written as its value, as
    ${hivevar:src}.orders is sales.orders after SET hivevar:src=sales: the Toolbox keeps each
    table by its name. One in quotes, or alone where a value goes, stays. Refused where no SET
    line gives one."""

    def blank(found: re.Match[str]) -> str:
        return " " * len(found[0]) if found[0][0] in "'\"-/" else found[0]

    names_alone = QUOTED_OR_COMMENT.sub(blank, hive)
    for found in reversed(list(_WORD_WITH_A_VARIABLE.finditer(names_alone))):
        word = found["word"]
        rest = HIVE_VARIABLE.sub("", word)
        if not found["before"] and not re.match(r"[`.]*[A-Za-z_]", rest):
            continue
        for name, written in unset_variables_in(word, given).items():
            raise ConversionRefused(
                f"{where} names {word}, and no SET line above it gives {written} a value",
                what="can't tell the name of a table",
                fix=f"In a copy of the script, add SET {name}=... above that statement, with "
                "the name it runs with. Then convert the copy")
        hive = (hive[:found.start("word")] + with_variables_filled_in(word, given)
                + hive[found.end("word"):])
    return hive


# --- A table built under another name, then renamed ------------------------------------------


def _give_last_names(statements: list[BatchStatement], script: str, database: str) -> None:
    """Have each table a script builds under a temporary name, then renames, be built under its
    last name, as in the usual swap: CREATE TABLE new, DROP TABLE jobs, RENAME new TO jobs.
    Refused where the script doesn't build the table it renames, and keeps it, or reads the
    table of the last name once the new one is begun."""
    own = [each for each in statements if each.script == script]
    for place, renaming in enumerate(own):
        if renaming.note != RENAMED:
            continue
        renamed = full_table_name(renaming.tree.find(exp.AlterRename).this, database)
        old, before = renaming.table, own[:place]
        begun = [number for number, each in enumerate(before)
                 if each.table == old and each.kind in MAKES]
        if not begun:
            _check_is_dropped(renaming, renamed, own[place + 1:])
            continue
        first = before[begun[0]]
        for each in before[begun[0]:]:
            if each.kind in WRITES and each.table != old and renamed in each.reads:
                raise ConversionRefused(
                    f"{each.where()} reads {renamed} as it was, after {first.where()} begins "
                    f"the table {renaming.where()} puts in its place",
                    what=f"can't build {renamed} under its own name",
                    fix=f"In a copy of the script, move the statement at {each.where()} above "
                    f"{first.where()}. Then convert the copy")
        for each in before:
            if each.kind == NOTHING and each.table in (old, renamed):
                is_property = each.note == PROPERTIES_SET and each.table == old
                if not is_property:
                    each.note = PASSED_OVER
            _name_again(each, old, renamed, database)
        _start_with_no_rows(statements, first, renaming, before)


def _check_is_dropped(renaming: BatchStatement, renamed: str,
                      later: list[BatchStatement]) -> None:
    """Refuse a RENAME of a table the script doesn't build, unless it drops it afterwards and
    reads it nowhere, as a swap does with the table it takes away."""
    is_read = any(renamed in each.reads for each in later)
    if is_read or not any(each.table == renamed and each.note == DROPPED for each in later):
        raise ConversionRefused(
            f"{renaming.where()} renames {renaming.table}, which the script doesn't build, to "
            f"{renamed}", what="can't rename a table for you",
            fix=f"In a copy of the script, to keep the old rows, write CREATE TABLE {renamed} "
            f"AS SELECT * FROM {renaming.table} in place of that line. If you don't need them, "
            "leave the line out. Then convert the copy")


def _name_again(statement: BatchStatement, old: str, new: str, database: str) -> None:
    """Have a statement name the table `new` wherever it names `old`."""
    if statement.tree is None:
        return
    named = [table for table in tables_named(statement.tree)
             if full_table_name(table, database) == old]
    new_database, short = split_table_name(new)
    for table in named:
        _keep_its_short_name(table)
        table.set("db", exp.to_identifier(new_database))
        table.set("this", exp.to_identifier(short))
    if statement.table == old:
        statement.table = new
    if named and statement.kind in WRITES:
        statement.reads = tables_it_reads(statement.tree, statement.table, database)
    if named and statement.kind in MAKES:
        statement.hive_alone = tags_as_written(sql_text(statement.tree))


def _start_with_no_rows(statements: list[BatchStatement], first: BatchStatement,
                        renaming: BatchStatement, before: list[BatchStatement]) -> None:
    """Have the first write of a table built under another name replace every row, as the
    RENAME does: a table with Partitions is dropped there instead, as an INSERT OVERWRITE keeps
    the Partitions it doesn't fill."""
    writes = [each for each in before if each.table == first.table and each.kind in WRITES]
    if not writes or writes[0].kind != INSERT:
        return
    if not insert_partitions(writes[0]):
        writes[0].tree.set("overwrite", True)
        return
    [tree] = trees_of(f"DROP TABLE IF EXISTS {first.table}")
    dropped = BatchStatement(first.script, first.line, renaming.text, tree, NOTHING,
                             first.table, note=DROPPED)
    statements.insert(statements.index(first), dropped)


# --- A DELETE --------------------------------------------------------------------------------


def _check_deletes(statements: list[BatchStatement],
                   described: Callable[[str], Description | None] | None) -> None:
    """Refuse a DELETE of some rows of a Partition, or of a table, showing the INSERT OVERWRITE
    that leaves the others. One of whole Partitions is a DROP PARTITION of them."""
    for each in statements:
        where = each.tree.args.get("where") if each.note == DELETED else None
        if where is None:
            continue
        known = known_table(statements, each.table)
        if known is None and described is not None:
            known = described(each.table)
        partitions = known.partitioned_by if known is not None else []
        for write in writes_to(statements, each.table):
            partitions = partitions or insert_partitions(write)
        conditions = [where.this]
        if isinstance(where.this, exp.And):
            conditions = list(where.this.flatten())
        rows = [condition for condition in conditions
                if not _is_of_partitions(condition, partitions)]
        if rows:
            _refuse_a_delete(each, conditions, rows, known, partitions)


def _is_of_partitions(condition: exp.Expression, partitions: list[str]) -> bool:
    """Whether a condition compares one partition column with something that isn't a column."""
    columns = [column.name.lower() for column in condition.find_all(exp.Column)
               if tag_name(column.name) is None]
    return (isinstance(condition, (*_COMPARISONS, exp.In, exp.Between))
            and len(columns) == 1 and columns[0] in partitions
            and condition.find(exp.Select) is None)


def _refuse_a_delete(delete: BatchStatement, conditions: list[exp.Expression],
                     rows: list[exp.Expression], known: Description | None,
                     partitions: list[str]) -> None:
    """Refuse a DELETE of some rows, `rows` its conditions on them, with the way out."""
    days = {}
    for condition in conditions:
        if condition not in rows and isinstance(condition, exp.EQ):
            column, value = condition.this, condition.expression
            if not isinstance(column, exp.Column) or tag_name(column.name) is not None:
                column, value = value, column
            days[column.name.lower()] = tags_as_written(sql_text(value))
    kept_day = [tags_as_written(sql_text(each)) for each in conditions if each not in rows]
    deleted = " AND ".join(tags_as_written(sql_text(each)) for each in rows)
    columns = known.columns if known is not None else []
    columns = [name for name in columns if name not in partitions]
    is_one_partition = bool(days) and set(days) == set(partitions)
    selected = ", ".join(columns) or "..."
    partition_filled = drop_advice = ""
    if is_one_partition:
        named = ", ".join(f"{name}={days[name]}" for name in partitions)
        partition_filled = f" PARTITION ({named})"
    elif partitions:
        partition_filled = f" PARTITION ({', '.join(partitions)})"
        selected = ", ".join([selected, *partitions])
        drop_advice = (". Where a Partition has no row left to keep, take it out with ALTER "
                       f"TABLE {delete.table} DROP PARTITION (...)")
    keeps = " AND ".join([*kept_day, f"NOT ({deleted})"])
    compared: dict[str, None] = {}
    for each in rows:
        names = (column.name.lower() for column in each.find_all(exp.Column))
        compared.update(dict.fromkeys(names))
    any_is_null = " OR ".join(f"{name_in_hive(name)} IS NULL" for name in compared)
    raise ConversionRefused(
        f"{delete.where()} takes out some rows and keeps others beside them, and a table's "
        "write() can only replace rows, never delete some",
        what=f"can't delete rows of {delete.table}",
        fix=f"In a copy of the script, write the rows to keep instead: INSERT OVERWRITE TABLE "
        f"{delete.table}{partition_filled} SELECT {selected} FROM {delete.table} WHERE "
        f"{keeps}. If the table has rows where {any_is_null}, DELETE keeps them, but "
        f"NOT ({deleted}) takes them out. To keep them, write (NOT ({deleted}) OR "
        f"{any_is_null}) in its place{drop_advice}. Then convert the copy")


def _writes_nothing(statement: BatchStatement) -> bool:
    """Whether a statement changes no table's rows: a SET, or one read past, such as a USE,
    SHOW, ANALYZE or MSCK REPAIR."""
    return statement.kind == SETTING or (
        statement.kind == NOTHING
        and statement.note in (PARTITIONED, PASSED_OVER, PROPERTIES_SET, RENAMED))


def _give_likes_their_columns(statements: list[BatchStatement], database: str,
                              described: Callable[[str], Description | None] | None) -> None:
    """Have each CREATE TABLE ... LIKE list the columns of the table it names, as the script's
    CREATE or DESCRIBE gives them. Refused, saying what to write, where neither does."""
    for each in statements:
        like = each.tree.find(exp.LikeProperty) if each.kind == CREATE else None
        if like is None:
            continue
        other = full_table_name(like.this, database)
        known = _table_created(statements, other)
        if (known is None or not all(known.columns.values())) and described is not None:
            known = described(other)
        if known is None or not all(known.columns.values()):
            raise ConversionRefused(
                f"{each.where()} makes {each.table} LIKE {other}, whose columns the script "
                "doesn't give", what="can't tell the columns of a table",
                fix=f"In a copy of the script, list the columns DESCRIBE {other} gives, as in "
                f"CREATE TABLE {each.table} (job_id BIGINT, status STRING), its partition "
                "columns in PARTITIONED BY (...). Then convert the copy")
        each.hive_alone = _create_of_columns(each.table, known)
        [each.tree] = trees_of(each.hive_alone)


def _create_of_columns(table: str, known: Description) -> str:
    """A CREATE TABLE of a table's columns, partition columns apart, as Hive."""
    listed = {True: [], False: []}
    for name, kind in known.columns.items():
        listed[name in known.partitioned_by].append(f"{name_in_hive(name)} {kind.upper()}")
    hive = f"CREATE TABLE {table} ({', '.join(listed[False])})"
    if listed[True]:
        hive += f" PARTITIONED BY ({', '.join(listed[True])})"
    return hive


def _refuse_values(insert: BatchStatement, known: Description | None) -> None:
    """Refuse an INSERT of rows written in the Hive itself, showing them as a SELECT."""
    columns = [name for name in _columns_listed(insert)
               or list(known.columns if known is not None else {})
               if name not in static_partition(insert)]
    selects = []
    for row in insert.tree.expression.expressions[:2]:
        values = [sql_text(value) for value in getattr(row, "expressions", None) or [row]]
        if not selects and len(columns) == len(values):
            values = [f"{value} AS {name_in_hive(column)}"
                      for value, column in zip(values, columns, strict=True)]
        selects.append(f"SELECT {', '.join(values)}")
    verb = "INSERT OVERWRITE" if is_overwrite(insert) else "INSERT INTO"
    raise ConversionRefused(
        f"{insert.where()} writes VALUES, rows written in the Hive itself, and a table's "
        "write() needs a query", what="can't read an INSERT as a query",
        fix="In a copy of the script, write its rows as a SELECT, with UNION ALL between two "
        f"rows, such as {verb} TABLE {sql_text(target_of(insert.tree))} "
        f"{' UNION ALL '.join(selects)}. Then convert the copy")


def _put_partitions_last(statement: BatchStatement) -> None:
    """Have each SELECT of a CREATE ... PARTITIONED BY (dt) AS give the partition columns last,
    as an INSERT's rows must."""
    partitions = insert_partitions(statement)
    selects = selects_stacked(statement.tree.expression)
    if not partitions or not selects:
        return
    names = [name.lower() for name in names_given_by(selects[0])]
    if (not set(partitions) <= set(names) or len(set(names)) < len(names)
            or not gives_one_each(statement.tree.expression, names)):
        return
    order = [name for name in names if name not in partitions] + partitions
    if order == names:
        return
    for select in selects:
        by_name = dict(zip(names, select.expressions, strict=True))
        select.set("expressions", [by_name[name] for name in order])
    _have_numbers_follow(statement.tree.expression, {
        place: order.index(name) + 1 for place, name in enumerate(names, 1)})


def _fill_tables_by_place(statements: list[BatchStatement],
                          described: Callable[[str], Description | None] | None) -> None:
    """Have each INSERT name the table's column each value fills, in the table's own order,
    with no list, and each UNION name its branches' columns as its first does. Hive does both
    by place, and all that reads the statements after this goes by name."""
    for each in statements:
        if each.kind == CREATE_AS:
            _put_partitions_last(each)
    inserts = [each for each in statements if each.kind == INSERT]
    for table in dict.fromkeys(each.table for each in inserts):
        own = [each for each in inserts if each.table == table]
        known = _table_filled(statements, own, described)
        order = _columns_in_order(own, known)
        for each in own:
            _fill_by_place(each, known, order)
    for each in statements:
        if each.kind in WRITES and each.tree is not None:
            _name_unions_by_place(each)


def _table_filled(statements: list[BatchStatement], own: list[BatchStatement],
                  described: Callable[[str], Description | None] | None) -> Description | None:
    """The table some INSERTs, `own`, fill, as its CREATE or DESCRIBE gives it, noting each
    that doesn't fit DESCRIBE's; None where neither does, or one doesn't fit."""
    known = _table_created(statements, own[0].table)
    is_described = known is None and described is not None
    if is_described:
        known = described(own[0].table)
    for each in own:
        if isinstance(each.tree.expression, exp.Values):
            _refuse_values(each, known)
    if not is_described or known is None:
        return known
    for each in own:
        each.why_it_misfits = _why_it_misfits(each, known)
        if each.why_it_misfits:
            each.misfit = list(known.columns)
    if any(each.misfit for each in own):
        return None
    for each in own:
        each.described = known
    return known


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
    selects = selects_stacked(insert.tree.expression)
    for branch, select in enumerate(selects, 1):
        if len(select.expressions) != len(filled):
            gives = f"branch {branch} of its UNION" if len(selects) > 1 else "its SELECT"
            return (f"{gives} gives {counted(len(select.expressions), 'value')}, and Hive "
                    f"needs {len(filled)}, for {in_words(filled)}")
    return ""


def _has_star(insert: BatchStatement) -> bool:
    """Whether an INSERT's query, or a branch of its UNION, gives a `*`."""
    items = []
    for select in selects_stacked(insert.tree.expression):
        items += select.expressions
    return any(is_star(item) for item in items)


def _table_created(statements: list[BatchStatement], table: str) -> Description | None:
    """A table's columns, as the statement that makes it gives them; None where none does, or
    a CREATE ... AS leaves one with no name."""
    for each in statements:
        if each.table == table and each.kind == CREATE:
            columns, partitions = created_columns(each)
            return Description(table, columns, partitioned_by=partitions)
        if each.table == table and each.kind == CREATE_AS:
            selects = selects_stacked(each.tree.expression)
            names = names_given_by(selects[0]) if selects else []
            if names and all(names) and "*" not in names:
                return Description(table, dict.fromkeys(names, ""),
                                   partitioned_by=insert_partitions(each))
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
    selects = selects_stacked(insert.tree.expression)
    names = names_given_by(selects[0]) if selects else []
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


def _fill_by_place(insert: BatchStatement, known: Description | None, order: list[str]
                   ) -> None:
    """Have one INSERT's query name the column of the table each value fills, in the table's
    `order`, with no list, and NULL for a column its list leaves out. One whose query doesn't
    give a value for each is left as it is written."""
    filled = _columns_filled(insert, known)
    if known is not None and known.partitioned_by and not insert_partitions(insert):
        # Hive fills every partition column from the rows, as PARTITION (dt) has it.
        target_of(insert.tree).set("partition", exp.Partition(
            expressions=[exp.column(name_in_hive(name)) for name in known.partitioned_by]))
    tree = insert.tree.copy()
    if not gives_one_each(tree.expression, filled):
        return
    listed = _columns_listed(insert)
    fixed = static_partition(insert)
    columns = [column for column in order if column not in fixed]
    if listed and not set(filled) <= set(columns):
        return
    selects = selects_stacked(tree.expression)
    table_columns = {*filled, *order, *(known.columns if known is not None else [])}
    insert.names_elsewhere = []
    for branch, select in enumerate(selects, 1 if len(selects) > 1 else 0):
        insert.names_elsewhere += _names_elsewhere(select, filled, table_columns, branch)
    _name_a_statements_query(insert, tree.expression, filled, always=bool(listed))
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
    for name, column in zip(names_given_by(select), filled, strict=True):
        if name in table_columns and column and name != column:
            found.append((branch, name, column))
    return found


def _name_unions_by_place(statement: BatchStatement) -> None:
    """Have each branch of each UNION, INTERSECT or EXCEPT of a statement, its CTEs' and
    subqueries' too, name its columns as the first branch does, as Hive joins them by place,
    and keep each name that differed, for convert to say."""
    for union in list(statement.tree.find_all(exp.SetOperation)):
        first, *others = selects_stacked(union)
        names = names_given_by(first)
        for branch, select in enumerate(others, 2):
            if names_given_by(select) != names and gives_one_each(select, names):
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
            _write_stars_out(selects_stacked(union), written_out, None)
        _name_unions_by_place(piece)
        if piece.kind == INSERT and known is not None and _has_star(piece):
            filled = _columns_filled(piece, known)
            _write_stars_out(selects_stacked(piece.tree.expression), written_out, filled)
            _fill_by_place(piece, known, list(known.columns))


def _selects_written_out(piece: BatchStatement, types: dict[str, dict[str, str]]
                         ) -> dict[int, exp.Select]:
    """Each SELECT of a write that has a `*`, by its id, as sqlglot writes it out from `types`;
    none where it can't."""
    # A `*` written out reads the columns by the names Hive gives them in the script.
    _, typed = _typed_parts(piece, _selects_with_a_star(piece.tree), types)
    return {select_id: select for select_id, select in typed.items()
            if not _gives_a_star(select)}


def _typed_parts(piece: BatchStatement, parts: list[exp.Expression],
                 types: dict[str, dict[str, str]]
                 ) -> tuple[exp.Expression | None, dict[int, exp.Expression]]:
    """A write's query as _typed_query types it, None where it can't, and each of `parts`,
    queries within it, as it is there, by its own id."""
    if not parts:
        return None, {}
    for number, part in enumerate(parts):
        part.meta["part"] = number
    typed = _typed_query(piece, types, names_proposed=False)
    found = {}
    for query in typed.find_all(exp.Query) if typed is not None else []:
        number = query.meta.get("part")
        if number is not None:
            found[id(parts[number])] = query
    for part in parts:
        del part.meta["part"]
    return typed, found


def selects_with_unknown_stars(piece: BatchStatement, types: dict[str, dict[str, str]]
                               ) -> list[exp.Select]:
    """Each SELECT of a write whose `*` stands for columns `types` doesn't tell."""
    written_out = _selects_written_out(piece, types)
    unknown = []
    for select in piece.tree.find_all(exp.Select):
        if any(map(is_star, select.expressions)) and id(select) not in written_out:
            unknown.append(select)
    return unknown


def _write_stars_out(selects: list[exp.Select], written_out: dict[int, exp.Select],
                     filled: list[str] | None) -> None:
    """Write the `*` of each SELECT out where one of them doesn't name its columns as `filled`,
    or, with None, as the first of them does."""
    shown = [written_out.get(id(select), select) for select in selects]
    names = filled or names_given_by(shown[0])
    if not all(gives_one_each(each, names) for each in shown):
        return
    if all(names_given_by(each) == names for each in shown):
        return
    for select, each in zip(selects, shown, strict=True):
        if each is not select:
            select.set("expressions", [item.copy() for item in each.expressions])


def _script_query_table(query: BatchStatement, statements: list[BatchStatement],
                        database: str) -> str | None:
    """The table a query writes when its script holds it alone, SET lines aside: named for
    the script, its file's name in lowercase with _ for each other character; None when the
    script holds more."""
    own = [each for each in statements
           if each.script == query.script and not _writes_nothing(each)]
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
    ticket 11): the last statement of its script but those that write no rows, such as a SET,
    and DROPs, which a script ends with to take out its Staging tables."""
    own = [each for each in statements if each.script == query.script
           and not _writes_nothing(each) and not isinstance(each.tree, exp.Drop)]
    return own[-1] is query


def _read_statements(script: str, line: int, text: str, in_use: str,
                     database: str) -> list[BatchStatement]:
    """One statement as a batch reads it: a FROM with several INSERTs as a write per target,
    each reading the shared FROM; any other as itself. `in_use` is the database a USE before
    it names, or the batch's own, `database`."""
    statement = _read_statement(script, line, text, in_use, database)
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
        if not can_be_written(insert):
            raise ConversionRefused(
                f"{_line_named(script, line)} is one FROM with several INSERTs, and the "
                f"Toolbox has no way to write its {_piece_not_written(insert)}",
                fix="In a copy of the script, write each INSERT as a statement of its own, "
                "with its FROM after its SELECT. Then convert the copy")
        write = BatchStatement(script, line, text, insert, INSERT,
                               note=ONE_FROM,
                               hive_alone=tags_as_written(sql_text(insert)),
                               lines_below=(_hive_line(target_of(insert), text) or 1) - 1)
        write.table = full_table_name(target_of(insert), database)
        write.reads = tables_it_reads(insert, write.table, database)
        writes.append(write)
    return writes


def _read_statement(script: str, line: int, text: str, in_use: str,
                    database: str) -> BatchStatement:
    """One statement, read by sqlglot where it can be, and sorted by what it does."""
    unread = ""
    passed_over = _READ_PAST.match(without_comments(text))
    if passed_over is not None:
        tree = exp.Command(this=passed_over[1].upper(),
                           expression=text[passed_over.end():].strip())
        return BatchStatement(script, line, text, tree, NOTHING, note=PASSED_OVER)
    if setting_given(text) is not None:
        _check_each_tag_is_whole(text, script, line)
        # Kept as it is written: sqlglot reads the /* of a folder in it as a comment's.
        tree = exp.Command(this="SET", expression=text[len("SET"):].strip())
        return BatchStatement(script, line, text, tree, SETTING)
    try:
        # sqlglot reads no PURGE after a DROP PARTITION, which skips the trash alone.
        trees = trees_of(re.sub(r"(?is)\A(\s*ALTER\s.*\))\s*PURGE\s*\Z", r"\1", text),
                         script, line)
    except sqlglot.errors.ParseError as error:
        trees = []
        # sqlglot's first line, its class path cut to the class: "Required keyword: 'this'
        # missing for And. Line 2, Col: 51."
        found = re.sub(r"<class '[\w.]*\.(\w+)'>", r"\1", str(error).splitlines()[0])
        unread = UNREAD + found.rstrip(".")
    if len(trees) != 1:
        return BatchStatement(script, line, text, None, OTHER, note=unread)
    tree = trees[0]
    is_named_again = in_use != database and _name_the_database(tree, in_use)
    statement = BatchStatement(script, line, text, tree, _kind(tree))
    if is_named_again and statement.kind in MAKES:
        statement.hive_alone = _with_databases_named(statement)
    if statement.kind in NAMES_A_TABLE:
        statement.table = full_table_name(target_of(tree), database)
    if statement.kind in WRITES:
        statement.reads = tables_it_reads(tree, statement.table, database)
    if statement.kind == CREATE_AS:
        statement.note = _create_note(tree)
    if statement.kind == NOTHING:
        statement.note = _why_nothing(tree)
    return statement


def _with_databases_named(statement: BatchStatement) -> str:
    """A statement after a USE with each table's Database named, which its tree has by now: in
    its own words where sqlglot can't write it."""
    if can_be_written(statement.tree):
        return tags_as_written(sql_text(statement.tree))
    text = readable_tags(statement.text)
    renamed = _tables_to_rename(statement, text, {}, "") or []
    return tags_as_written(_with_written_in(text, renamed, 0, len(text)))


def _name_the_database(tree: exp.Expression, database: str) -> bool:
    """Name `database` for each table a statement names without one, but its CTEs, and say
    whether there was any."""
    derived = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    bare = [] if isinstance(tree, exp.Use) else [
        table for table in tree.find_all(exp.Table)
        if not table.db and isinstance(table.this, exp.Identifier)
        and table.name.lower() not in derived]
    for table in bare:
        table.set("db", exp.to_identifier(database))
    return bool(bare)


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
    if isinstance(tree, exp.Insert) and isinstance(target_of(tree), exp.Table):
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
    if isinstance(tree.this, exp.Schema) or tree.find(exp.LikeProperty):
        return CREATE
    return OTHER


# The note of each statement a Saved table does itself, by what its tree is or holds.
_NOTES_OF_NOTHING = {exp.Drop: DROPPED, exp.TruncateTable: TRUNCATED, exp.Delete: DELETED,
                     exp.AlterRename: RENAMED, exp.AlterSet: PROPERTIES_SET,
                     exp.DropPartition: PARTITION_DROPPED}


def _why_nothing(tree: exp.Expression) -> str:
    """Why a statement a Saved table does itself becomes nothing, as batch.md says it."""
    for kind, note in _NOTES_OF_NOTHING.items():
        if tree.find(kind):
            return note
    if isinstance(tree, exp.Alter) or _is_command(tree, "MSCK"):
        return PARTITIONED
    return PASSED_OVER


def _is_one_a_saved_table_does(tree: exp.Expression) -> bool:
    """Whether a statement is one a Saved table does itself, a DROP or TRUNCATE of a table, a
    DELETE, an ADD or DROP PARTITION, a RENAME, a SET TBLPROPERTIES, or MSCK REPAIR; or one
    that writes no rows, USE, SHOW or ANALYZE."""
    if isinstance(tree, (exp.Drop, exp.TruncateTable, exp.Delete)):
        return isinstance(target_of(tree), exp.Table)
    if isinstance(tree, exp.Alter):
        if properties_set(tree) or isinstance(tree.args["actions"][0], exp.AlterRename):
            return True
        added = re.search(r"\bADD\s+(IF\s+NOT\s+EXISTS\s+)?PARTITION\b", sql_text(tree),
                          re.IGNORECASE)
        return added is not None or tree.find(exp.DropPartition) is not None
    if isinstance(tree, (exp.Use, exp.Show, exp.Analyze)):
        return True
    return any(_is_command(tree, word) for word in ("MSCK", "SHOW", "ANALYZE"))


def properties_set(tree: exp.Expression) -> dict[str, str]:
    """The table properties an ALTER TABLE ... SET TBLPROPERTIES sets, and each one's value."""
    if not isinstance(tree, exp.Alter):
        return {}
    found = {}
    for action in tree.args["actions"]:
        if isinstance(action, exp.AlterSet):
            for each in action.find_all(exp.Property):
                found[each.this.name] = each.args["value"].name
    return found


def target_of(tree: exp.Expression) -> exp.Expression | None:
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


def full_table_name(table: exp.Expression | None, database: str) -> str | None:
    """A table's name as db.table, in small letters, as Hive keeps it; `database` when it is
    named without one."""
    if not isinstance(table, exp.Table):
        return None
    return f"{(table.db or database).lower()}.{table.name.lower()}"


def tables_it_reads(tree: exp.Expression, written: str | None, database: str) -> list[str]:
    """Each table a statement reads, once, in order: every table it names but the one it
    writes and its CTEs."""
    named = [full_table_name(table, database) for table in tables_named(tree)]
    return [name for name in dict.fromkeys(named) if name != written]


def tables_named(tree: exp.Expression) -> list[exp.Table]:
    """Each place a statement names a table: the one it writes, and each it reads but its own
    CTEs, which a name with no Database may be."""
    derived = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    target = target_of(tree) if isinstance(tree, (exp.Insert, exp.Create)) else None
    return [table for table in tree.find_all(exp.Table)
            if table is target or table.db or table.name.lower() not in derived]


def _create_note(tree: exp.Expression) -> str:
    """What the checklist says of a CREATE ... AS: that it was a view, or a temporary table."""
    if tree.args.get("kind") == "VIEW":
        return "was a view"
    return TEMPORARY if makes_a_temporary_table(tree) else ""


def is_a_view(statement: BatchStatement) -> bool:
    """Whether a statement makes a view, whose rows are what its tables hold when it is read,
    unlike a materialized one's."""
    tree = statement.tree
    return (isinstance(tree, exp.Create) and tree.args.get("kind") == "VIEW"
            and tree.find(exp.MaterializedProperty) is None)


def makes_a_temporary_table(tree: exp.Expression) -> bool:
    """Whether a CREATE makes a table for its session alone, new and empty each run."""
    properties = tree.args.get("properties")
    return properties is not None and any(isinstance(each, exp.TemporaryProperty)
                                          for each in properties.expressions)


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


def tables_read_as_they_were(ordered: list[BatchStatement],
                             names: dict[str, str]) -> list[str]:
    """Each table the batch reads as it was, not its own copy in dev, by its name, once."""
    read = []
    for each in ordered:
        if each.kind == CREATE:
            continue  # It reads nothing itself: each table its writes read is read there.
        in_dev = names_by_then(ordered, each, names)
        as_they_were = set()
        if each.kind in WRITES and each.tree is not None:
            as_they_were = {full_table_name(table, table.db) for table in
                            each.tree.find_all(exp.Table) if table.meta.get(AS_IT_WAS)}
        read += [table for table in each.reads if table not in in_dev or table in as_they_were]
    return list(dict.fromkeys(read))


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


def is_overwrite(statement: BatchStatement) -> bool:
    """Whether a write replaces what its table held: a CREATE ... AS, a query alone, or an
    INSERT OVERWRITE."""
    return statement.kind != INSERT or bool(statement.tree.args.get("overwrite"))


def static_partition(statement: BatchStatement) -> dict[str, str]:
    """The partition columns a write gives a value in its PARTITION(...), and each value's
    Hive."""
    if statement.kind != INSERT:
        return {}
    return {name: sql_text(value) for name, value in static_values(statement.tree).items()}


def stacked_hive(texts: list[str], partitions: list[str], *, one_partition: bool) -> str:
    """Several writes to one table, each an INSERT's Hive, as the Hive of one write, as
    stacked_insert stacks them."""
    inserts = [trees_of(text)[0] for text in texts]
    stacked = stacked_insert(inserts, partitions, one_partition=one_partition)
    return tags_as_written(sql_text(stacked))


def stacked_insert(inserts: list[exp.Insert], partitions: list[str], *,
                   one_partition: bool) -> exp.Insert:
    """Several INSERTs into one table as one: the first one's INSERT, its query the UNION ALL
    of each one's, in order. Where a piece gives a partition column a value, each piece gives
    it as a column of its rows instead, at that column's place in `partitions`, the table's,
    so the one write fills each Partition from its rows; but with `one_partition`, where every
    piece fills one Partition, the INSERT names that Partition, which it then empties even
    with no rows. Each piece's CTEs go in the one WITH at its top; one named as a CTE of a
    piece before it is named <name>_<its piece's number>, and its piece reads it so."""
    _check_columns_line_up(inserts, partitions)
    ctes: list[exp.CTE] = []
    queries = []
    for number, insert in enumerate(inserts, 1):
        query = insert.expression.copy()
        ctes += _ctes_taken_off(insert, query, {cte.alias.lower() for cte in ctes}, number)
        if not one_partition:
            _give_fixed_partitions(query, insert, partitions)
        queries.append(query)
    # Hive fills a table's columns by place, and a Stack matches them by name: each piece
    # names its columns as the first does.
    named = names_given_by(selects_stacked(queries[0])[0])
    for query, insert in zip(queries[1:], inserts[1:], strict=True):
        if gives_one_each(query, named):
            _name_by_place(query, named, sql_text(insert))
    stacked = queries[0]
    for query in queries[1:]:
        stacked = exp.union(stacked, query, distinct=False)
    first = inserts[0].copy()
    first.set("with_", None)
    if not one_partition and any(static_values(each) for each in inserts):
        target_of(first).set("partition", exp.Partition(
            expressions=[exp.column(name_in_hive(name)) for name in partitions]))
    first.set("expression", stacked)
    if ctes:
        first.set("with_", exp.With(expressions=ctes))
    return first


def _give_fixed_partitions(query: exp.Expression, insert: exp.Expression,
                           partitions: list[str]) -> None:
    """Have each SELECT of a query give each value its INSERT's PARTITION(...) fixes as a
    column, at its place among the partition columns its rows already give last, whose numbers
    in GROUP BY and ORDER BY follow them."""
    fixed = static_values(insert)
    if not fixed:
        return
    given = [name for name in partitions if name not in fixed]
    for select in selects_stacked(query):
        items = list(select.expressions)
        first_given = len(items) - len(given)
        own, by_name = items[:first_given], dict(zip(given, items[first_given:], strict=True))
        for name in partitions:
            own.append(by_name.get(name) or _as_a_column(name, fixed[name]))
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
        named = target_of(each).args.get("partition")
        names = {(part.this if isinstance(part, exp.EQ) else part).name.lower()
                 for part in (named.expressions if named is not None else [])}
        line_up = line_up and not isinstance(each.this, exp.Schema) and names == set(partitions)
        for select in selects_stacked(each.expression):
            if not any(is_star(item) for item in select.expressions):
                counts.add(len(select.expressions) + len(static_values(each)))
    if not line_up or len(counts) > 1:
        table = exp.table_name(target_of(inserts[0]))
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


def static_values(insert: exp.Expression) -> dict[str, exp.Expression]:
    """An INSERT's PARTITION(...) values, by column."""
    partition = target_of(insert).args.get("partition")
    if partition is None:
        return {}
    values = {}
    for part in partition.expressions:
        if isinstance(part, exp.EQ):
            values[part.this.name.lower()] = part.expression
    return values


def reads_itself(statement: BatchStatement, database: str) -> bool:
    """Whether a write reads the table it writes, as an incremental INSERT does."""
    return bool(reads_of_its_own(statement, database))


def reads_of_its_own(statement: BatchStatement, database: str) -> list[exp.Table]:
    """Each read, in a write, of the table it writes."""
    target = target_of(statement.tree)
    return [table for table in tables_named(statement.tree)
            if table is not target and full_table_name(table, database) == statement.table]


def is_final_query(statement: BatchStatement) -> bool:
    """Whether a batch's statement is its script's Final query, a query a Saved table is made
    of, as batch_statements marks it (ticket 11). Only a query that writes a table is marked,
    so its kind is QUERY."""
    return statement.final_query


def names_by_then(ordered: list[BatchStatement], statement: BatchStatement,
                  names: dict[str, str]) -> dict[str, str]:
    """The tables a statement reads as their copies in dev: each the batch makes before it,
    and the one it writes. A table it reads that the batch writes only later is read as it
    was, but by a view, which is read after that."""
    earlier = ordered if is_a_view(statement) else ordered[:ordered.index(statement)]
    before = {each.table for each in earlier if each.kind in MAKES}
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
    for table in tables_named(tree):
        dev = names.get(full_table_name(table, database))
        if dev is not None and not table.meta.get(AS_IT_WAS):
            _keep_its_short_name(table)
            dev_database, short = split_table_name(dev)
            table.set("db", exp.to_identifier(dev_database))
            table.set("this", exp.to_identifier(short))
    return tags_as_written(sql_text(tree))


# In a statement's own words, with its strings and comments blanked out: what may stand between
# the table an INSERT fills and its query; the INSERT before that table; the AS before the query
# of a CREATE ... AS; and a bracket, or the SELECT or FROM that starts the query after a WITH.
_UP_TO_ITS_QUERY = re.compile(
    r"(\s*PARTITION\s*\([^()]*\))?(\s*IF\s+NOT\s+EXISTS\b)?"
    r"(\s*\((?!\s*(?:SELECT|WITH|FROM)\b)[^()]*\))?", re.IGNORECASE)
_INSERTS = re.compile(r"\bINSERT\s+(?P<how>OVERWRITE|INTO)\s+(?:TABLE\s+)?\Z", re.IGNORECASE)
_AS_A_QUERY = re.compile(r"\bAS\s+(?=\(*\s*(?:SELECT|WITH|FROM)\b)", re.IGNORECASE)
_BRACKET_OR_QUERY = re.compile(r"[()]|\b(?:SELECT|FROM)\b", re.IGNORECASE)


@dataclass
class OwnWords:
    """A write in its script's own words but for the names of its tables: `insert`, as
    insert_hive gives it, and `query`, the query in it."""

    insert: str
    query: str


def insert_in_own_words(statement: BatchStatement, names: dict[str, str], database: str,
                        overwrite: bool) -> OwnWords | None:
    """What insert_hive gives, in the script's own words: for Hive sqlglot reads and can't
    write again (can_be_written), or that the Toolbox stops on. None where the statement's tree
    does more than its words say, as one a Staging table's query was folded into does."""
    changed = statement.folded or statement.newest is not None or statement.note == ONE_FROM
    if changed or statement.tree is None or isinstance(statement.tree, exp.Command):
        return None
    text = readable_tags(statement.text)
    renamed = _tables_to_rename(statement, text, names, database)
    if renamed is None:
        return None
    dev = sql_text(exp.to_table(names[statement.table]))
    if statement.kind == INSERT:
        written = _own_words_of_insert(statement, text, renamed, dev, overwrite)
    else:
        written = _own_words_of_query(statement, text, renamed, dev)
    if written is None:
        return None
    return OwnWords(tags_as_written(written.insert), tags_as_written(written.query))


def _own_words_of_insert(statement: BatchStatement, text: str,
                         renamed: list[tuple[int, int, str]], dev: str, overwrite: bool
                         ) -> OwnWords | None:
    """An INSERT into the table in dev, its WITH before it, as Hive takes one."""
    target = _place_of_table(target_of(statement.tree), text)
    if target is None:
        return None
    bare = without_quoted(text)
    inserts = _INSERTS.search(bare, 0, target[0])
    if inserts is None:
        return None
    query_at = _UP_TO_ITS_QUERY.match(bare, target[1]).end()
    before = _with_written_in(text, renamed, 0, inserts.start())
    query = _with_written_in(text, renamed, query_at, len(text))
    how = "OVERWRITE" if overwrite else inserts["how"].upper()
    return OwnWords(f"{before}INSERT {how} TABLE {dev}{text[target[1]:query_at]}{query}",
                    (before + query.lstrip()).strip())


def _own_words_of_query(statement: BatchStatement, text: str,
                        renamed: list[tuple[int, int, str]], dev: str) -> OwnWords | None:
    """An INSERT OVERWRITE of the table in dev with a query alone, or a CREATE ... AS's: after
    the query's WITH, as Hive takes no WITH after an INSERT."""
    query_at = 0
    if statement.kind == CREATE_AS:
        found = _AS_A_QUERY.search(without_quoted(text))
        if found is None:
            return None
        query_at = found.end()
    query = _with_written_in(text, renamed, query_at, len(text)).strip()
    bare, starts, depth = without_quoted(query), 0, 0
    if re.match(r"WITH\b", bare, re.IGNORECASE):
        for found in _BRACKET_OR_QUERY.finditer(bare):
            if found[0] in "()":
                depth += 1 if found[0] == "(" else -1
            elif depth == 0:
                starts = found.start()
                break
    filled = ", ".join(sql_text(name_in_hive(name)) for name in insert_partitions(statement))
    partition = f" PARTITION ({filled})" if filled else ""
    return OwnWords(f"{query[:starts]}INSERT OVERWRITE TABLE {dev}{partition}\n"
                    f"{query[starts:]}", query)


def _with_written_in(text: str, renamed: list[tuple[int, int, str]], start: int, end: int
                     ) -> str:
    """`text` from `start` to `end`, each place in it that `renamed` gives, as where it starts
    and ends and what to write there, written so."""
    pieces, at = [], start
    for first, last, written in renamed:
        if start <= first and last <= end:
            pieces += [text[at:first], written]
            at = last
    return "".join([*pieces, text[at:end]])


def _place_of_table(table: exp.Table, text: str) -> tuple[int, int] | None:
    """Where a table's name starts and ends in `text`, its Database's with it, or None where
    sqlglot's tree doesn't say, or was changed since it was read."""
    places = []
    for part in (table.args.get("db"), table.this):
        start = part.meta.get("start") if part is not None else None
        if not isinstance(start, int):
            continue
        end = part.meta["end"] + 1
        if text[start:end].strip("`").lower() != part.name.lower():
            return None
        places += [start, end]
    if not isinstance(table.this.meta.get("start"), int):
        return None
    return min(places), max(places)


def _tables_to_rename(statement: BatchStatement, text: str, names: dict[str, str],
                      database: str) -> list[tuple[int, int, str]] | None:
    """Where in its text a statement names a table otherwise than with_dev_names does, and the
    name that gives it, in order; None where its tree doesn't say."""
    renamed = []
    for table in tables_named(statement.tree):
        place = _place_of_table(table, text)
        if place is None:
            if table is target_of(statement.tree):
                continue  # Named again by a RENAME: what writes it finds its place.
            return None
        dev = None
        if not table.meta.get(AS_IT_WAS):
            dev = names.get(full_table_name(table, database))
        named = table.args.get("db")
        if dev is not None:
            alias = _short_name_read_by(table)
            if alias is None:
                return None
            renamed.append((*place, sql_text(exp.to_table(dev)) + alias))
        elif named is not None and "start" not in named.meta:  # The Database a USE gave it.
            whole = exp.Table(this=name_in_hive(table.name), db=name_in_hive(table.db))
            renamed.append((*place, sql_text(whole)))
    return sorted(renamed)


def _short_name_read_by(table: exp.Table) -> str | None:
    """The alias _keep_its_short_name would give a table, as Hive after its name, "" for none;
    None where a column is read by the table's full name, which no alias stands for."""
    select = table.find_ancestor(exp.Select)
    if table.alias or select is None or not isinstance(table.parent, (exp.From, exp.Join)):
        return ""
    own = [column for column in select.find_all(exp.Column)
           if column.table.lower() == table.name.lower()]
    if any(column.db for column in own):
        return None
    return f" {sql_text(exp.to_identifier(table.name))}" if own else ""


def _keep_its_short_name(table: exp.Table) -> None:
    """Before a table a query reads with no alias takes another name, have it keep its short
    one as its alias, where the query's columns are read by that, stg.job_id, or by its full
    name, ops.stg.job_id, which then reads the short one."""
    select = table.find_ancestor(exp.Select)
    if table.alias or select is None or not isinstance(table.parent, (exp.From, exp.Join)):
        return
    own = [column for column in select.find_all(exp.Column)
           if column.table.lower() == table.name.lower()
           and column.db.lower() in ("", table.db.lower())]
    for column in own:
        column.set("db", None)
    if own:
        table.set("alias", exp.TableAlias(this=exp.to_identifier(table.name)))


def original_hive(statement: BatchStatement, database: str) -> str:
    """The original for compare, with a folded Final query's Staging tables in its WITH.

    Its script can drop those tables before compare runs. Keep the original names of
    every source, even those the converted query reads from Dev.
    """
    if statement.kind == QUERY and statement.folded:
        return with_dev_names(statement, {}, database)
    return statement.hive_alone or statement.text


def needs_original_database(statement: BatchStatement) -> bool:
    """Whether the original has a target or source named without its Database."""
    tree = statement.tree
    if tree is None:
        return False
    if statement.kind != QUERY and not target_of(tree).db:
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
        if each.kind != QUERY and target_of(each.tree).catalog:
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
            selects = selects_stacked(each.tree.expression)
            items = selects[0].expressions if selects else []
            created = [_hive_name(item, place).lower() for place, item in enumerate(items)]
            if any(is_star(item) for item in items):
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
    if not can_be_written(query):
        return []
    [named] = read_hive(columns_named(sql_text(query)).hive)
    selects = selects_stacked(named)
    names = names_given_by(selects[0]) if selects else []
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
        _fill_by_place(insert, dev_table, columns)
        tree = insert.tree
        if isinstance(tree.this, exp.Schema):
            raise ConversionRefused(f"its INSERT lists columns that don't pair with {dev}'s")
    query = _query_against_dev(tree, dev, database)
    _check_comparison_selects(query)
    chosen = None
    if isinstance(tree, exp.Insert) and target_of(tree).args.get("partition"):
        chosen = _add_compare_partition(tree, query, partitions)
    for source in _comparison_sources(query):
        if full_table_name(source, database) == dev.lower():
            raise ConversionRefused(f"the original query reads {dev} itself")
        if not source.db:
            source.set("db", exp.to_identifier(database))
    if not can_be_written(query):
        raise ConversionRefused("the Toolbox has no way to write the query's "
                                f"{_piece_not_written(query)}, so it can't send it beside "
                                f"{dev}'s")
    return sql_text(query), chosen


def _check_comparison_selects(tree: exp.Expression) -> None:
    """Hive needs a column after SELECT even where the parser accepts an empty list."""
    if any(not select.expressions for select in tree.find_all(exp.Select)):
        raise ConversionRefused("each SELECT needs at least one column")


def _query_against_dev(tree: exp.Expression, dev: str, database: str) -> exp.Expression:
    """A read alone, keeping the WITH of an INSERT or CREATE AS that writes to Dev."""
    query = tree
    if isinstance(tree, (exp.Insert, exp.Create)):
        if full_table_name(target_of(tree), database) != dev.lower():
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
    values = static_values(insert)
    if (not isinstance(query, exp.Select) or not values or set(values) != set(partitions)
            or len(target_of(insert).args["partition"].expressions) != len(values)):
        raise ConversionRefused("the INSERT needs one fixed value for each partition column")
    chosen = {}
    for name, value in values.items():
        if not isinstance(value, exp.Literal):
            raise ConversionRefused(f"the Partition needs a fixed value for {name}")
        chosen[name] = value.this
        query.select(exp.alias_(value.copy(), name), copy=False)
    return chosen


def can_be_written(tree: exp.Expression) -> bool:
    """Whether sqlglot can write a tree it read as Hive again: it reads a NAMED_STRUCT, and
    can't."""
    try:
        sql_text(tree)
    except sqlglot.errors.UnsupportedError:
        return False
    return True


def _piece_not_written(tree: exp.Expression) -> str:
    """The kind of the smallest piece can_be_written finds it can't, such as STRUCT."""
    pieces = reversed(list(tree.walk(bfs=True)))
    return next(piece for piece in pieces if not can_be_written(piece)).key.upper()


def insert_hive(statement: BatchStatement, names: dict[str, str], database: str,
               overwrite: bool) -> str:
    """The Hive of a write as its Saved table makes it: a CREATE ... AS as an INSERT OVERWRITE
    of its query, an INSERT as written, INSERT OVERWRITE when `overwrite`, as a TRUNCATE before
    an INSERT INTO makes it; each table `names` holds named as its copy in dev, those the
    batch writes before it, as names_by_then gives them. CantBeWritten where sqlglot reads the
    statement and can't write it."""
    if not can_be_written(statement.tree):
        raise CantBeWritten("the Toolbox has no way to write its "
                            f"{_piece_not_written(statement.tree)}")
    swapped = trees_of(with_dev_names(statement, names, database))[0]
    written = exp.to_table(names[statement.table])
    if statement.kind == CREATE_AS:
        swapped = _insert_of(written, swapped.expression, insert_partitions(statement))
    elif statement.kind == QUERY:
        swapped = _insert_of(written, swapped, [])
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
    """The names of the columns a write's query gives, as Hive names them: for a table whose
    Statement didn't build, which no type is known for. "*" is the columns of a *."""
    query = statement.tree if statement.kind == QUERY else statement.tree.expression
    if not isinstance(query, _QUERIES):
        return []
    return [name.lower() for name in output_names(query)]


# Hive's names for the types sqlglot works out for a value: one not here, such as a decimal's,
# whose precision it would need, is left untold. sqlglot calls a year(...) a TINYINT, which
# holds nothing past 127, where Hive gives an int.
_HIVE_TYPES = {
    exp.DataType.Type.TINYINT: "int", exp.DataType.Type.SMALLINT: "int",
    exp.DataType.Type.INT: "int", exp.DataType.Type.BIGINT: "bigint",
    exp.DataType.Type.FLOAT: "float", exp.DataType.Type.DOUBLE: "double",
    exp.DataType.Type.VARCHAR: "string", exp.DataType.Type.TEXT: "string",
    exp.DataType.Type.BOOLEAN: "boolean", exp.DataType.Type.DATE: "date",
    exp.DataType.Type.TIMESTAMP: "timestamp",
}


def holds_a_stack(statement: BatchStatement) -> bool:
    """Whether a UNION, or an EXCEPT or an INTERSECT, is in a write's query."""
    return statement.tree is not None and statement.tree.find(exp.SetOperation) is not None


def typed_selected_columns(statement: BatchStatement,
                           types: dict[str, dict[str, str]]) -> dict[str, str]:
    """The columns a write's query gives, by the names types_by_place gives them, each with the
    type Hive 3.1.3 gives it (_HiveTyper), worked out from the tables it reads, `types` each
    table's columns by its name, such as {"ops.jobs": {"team": "string"}}: for a query kept
    whole as Hive, whose Statement gives none. A column whose type nothing tells is "", and so
    is every column when sqlglot can't read the query. Where nothing tells the columns of its
    `*`, "*" is one of them, which convert_query refuses. A `*` that gives a name twice is
    refused here: a table holds it once."""
    names = selected_columns(statement)
    given = types_by_place(statement, types)
    if "*" not in names:
        return dict(given) or dict.fromkeys(names, "")
    if not given or _has_star_over_using(statement.tree):
        return {"*": ""}
    named = [name for name, _ in given]
    twice = list(dict.fromkeys(name for name in named if named.count(name) > 1))
    if twice and "*" not in named:
        raise ConversionRefused(
            f"the * at {statement.where()} gives {in_words(twice)} more than once, and a table "
            "holds one column of each name", what=_NO_COLUMNS_OF_A_STAR,
            fix="In a copy of the script, list the columns in place of the *, each name once. "
            f"To keep a second {twice[0]}, name it with AS, such as AS {twice[0]}_2. Then "
            "convert the copy")
    return dict(given)


# What convert's refusal of a `*` says it couldn't do.
_NO_COLUMNS_OF_A_STAR = "couldn't make a table's columns of a *"


def _gives_a_star(select: exp.Select) -> bool:
    return any(is_star(item) for item in select.expressions)


def _selects_with_a_star(tree: exp.Expression) -> list[exp.Select]:
    return [select for select in tree.find_all(exp.Select) if _gives_a_star(select)]


def _has_star_over_using(tree: exp.Expression) -> bool:
    """Whether a `*` in a statement gives the columns of a JOIN ... USING, whose order in Hive
    is its own, and an INSERT fills a table by it."""
    for select in _selects_with_a_star(tree):
        if any(join.args.get("using") for join in select.args.get("joins") or []):
            return True
    return False


def types_by_place(statement: BatchStatement, types: dict[str, dict[str, str]]
                   ) -> list[tuple[str, str]]:
    """Each column a write's query gives, in order, each `*` written out: its name, the one
    convert proposes where it has none, or Hive's where convert proposes none, as in a UNION;
    and its type, "" where nothing tells it. None at all when sqlglot can't read the query."""
    return [(name, kind) for name, kind, _ in _typed_columns(statement, types)]


def _typed_columns(statement: BatchStatement, types: dict[str, dict[str, str]]
                   ) -> list[tuple[str, str, bool]]:
    """Each column as types_by_place gives it, and whether it reads one whose type isn't told,
    "" in `types`."""
    typed = _typed_query(statement, types, names_proposed=True)
    if typed is None:
        return []
    kinds, reads_untold = [], []
    typer = _HiveTyper(typed, types)
    given = typer.types_given_by(typed)
    for place, (select, kind) in enumerate(zip(typed.selects, given, strict=True)):
        is_untold = typer.reads_an_untold_type(typed, place)
        if isinstance(select, exp.Aliases):  # EXPLODE(sizes) AS (size, runs)
            kinds += [""] * len(select.aliases)
            reads_untold += [is_untold] * len(select.aliases)
        else:
            kinds.append("" if kind in (None, _NULLS_TYPE) else kind)
            reads_untold.append(is_untold)
    names = [name.lower() for name in output_names(typed)]
    return list(zip(names, kinds, reads_untold, strict=True))


def read_as_one(pieces: list[BatchStatement]) -> BatchStatement:
    """The writes that fill one table as one statement, to read its columns' types from: the
    CREATE ... AS that makes it, whose types the later ones are cast to; or, of several INSERTs,
    the UNION ALL of their queries, whose columns are each of the one type Hive makes of all
    the values saved there. A Partition a write fixes is no column of it."""
    if len(pieces) == 1 or pieces[0].kind == CREATE_AS:
        return pieces[0]
    inserts = [query_written(each) for each in pieces]
    queries = []
    for insert in inserts:
        with_ = insert.args.get("with_")
        if with_ is not None:
            insert.expression.set("with_", with_.pop())
        queries.append(insert.expression)
    inserts[0].set("expression", exp.union(*queries, distinct=False))
    return replace(pieces[0], tree=inserts[0], kind=INSERT)


def types_of_untold_reads(statement: BatchStatement, types: dict[str, dict[str, str]]
                          ) -> dict[str, str]:
    """Each column a write's query gives that reads one whose type isn't told, "" in `types`,
    itself or through a query it reads: its name, and the type Hive gives it whatever that one
    is, as a count is a bigint, or "" where that type decides it. Every column, "", of a query
    that reads such a table and that sqlglot can't type."""
    tables = {table.name.lower() for table in statement.tree.find_all(exp.Table)}
    if not any("" in columns.values() for name, columns in types.items()
               if split_table_name(name)[1] in tables):
        return {}
    typed = _typed_columns(statement, types)
    if not typed:
        return dict.fromkeys(selected_columns(statement), "")
    return {name: kind for name, kind, is_untold in typed if is_untold}


# Hive's name for the type of a NULL typed in, which goes with any other.
_NULLS_TYPE = "void"
# The type of each of these whatever it reads, where sqlglot says another.
_TYPES_WHATEVER_READ = {exp.Null: _NULLS_TYPE, exp.LastDay: "string"}
# What gives a value as it reads it, a Window by the function it is over.
_GIVES_WHAT_IT_READS = (exp.Paren, exp.Alias, exp.Lag, exp.Lead, exp.FirstValue, exp.LastValue,
                        exp.Nullif, exp.IgnoreNulls, exp.RespectNulls, exp.Window)
# What picks one of several values, as a CASE does.
_PICKS_ONE = (exp.Case, exp.If, exp.Coalesce, exp.Nvl2, exp.Greatest, exp.Least)
# Hive's sign for each calculation, by sqlglot's class: a % is typed as a * is.
_CALCULATIONS = {exp.Add: "+", exp.Sub: "-", exp.Mul: "*", exp.Div: "/", exp.Mod: "*"}
_OF_ONE_NUMBER = (exp.Neg, exp.Abs, exp.Round, exp.Ceil, exp.Floor)


class _HiveTyper:
    """The type Hive 3.1.3 gives each value of a query sqlglot has read and qualified, by
    hive_types's rules: sqlglot's own say an int for a text plus 1, a date for one day less
    another, and a UNION ALL's column is of its first SELECT's type."""

    def __init__(self, query: exp.Expression, types: dict[str, dict[str, str]]) -> None:
        self.types = types
        self.scopes = {id(scope.expression): scope for scope in traverse_scope(query)}
        self.given: dict[int, list[str | None]] = {}  # each query's, by its id
        # Whether each column reads a type not told, by its query's id and its place there.
        self.untold: dict[tuple[int, int], bool] = {}

    def types_given_by(self, query: exp.Expression) -> list[str | None]:
        """The type of each column a query gives, in order; None for one nothing tells."""
        query = query.unnest()
        if id(query) not in self.given:
            found = self.types_before_a_cut(query)
            cut_to = query.meta.get(_CUT_TO)
            if cut_to and len(query.named_selects) == len(found):
                found = [cut_to.get(name.lower(), kind)
                         for name, kind in zip(query.named_selects, found, strict=True)]
            self.given[id(query)] = found
        return self.given[id(query)]

    def types_before_a_cut(self, query: exp.Expression) -> list[str | None]:
        """types_given_by, but of a query folded from a staging table, before that table's own
        types cut its values."""
        if isinstance(query, exp.SetOperation):
            first, second = (self.types_given_by(side) for side in (query.this,
                                                                    query.expression))
            if len(first) != len(second):
                return [None] * len(first)
            return [_type_together(pair, stacked=True)
                    for pair in zip(first, second, strict=True)]
        scope = self.scopes.get(id(query))
        if not isinstance(query, exp.Select) or scope is None:
            return [None] * len(query.selects)
        return [self.type_of(item, scope) for item in query.expressions]

    def type_of(self, value: exp.Expression, scope: Scope) -> str | None:
        """The type of one value of the SELECT `scope` is of; None where nothing tells it."""
        if isinstance(value, (exp.Column, exp.Subquery)):
            return self._type_read(value, scope)
        if isinstance(value, _GIVES_WHAT_IT_READS):
            return self.type_of(value.this, scope)
        if isinstance(value, _PICKS_ONE):
            return self._type_of_the_one_picked(value, scope)
        if type(value) in _CALCULATIONS:
            return self._type_of_a_calculation(value, scope)
        if isinstance(value, (*_AGGREGATES, *_OF_ONE_NUMBER, exp.TimestampTrunc)):
            return self._type_of_a_function(value, scope)
        return _type_alone(value)

    def _type_read(self, column: exp.Column | exp.Subquery, scope: Scope) -> str | None:
        """A column's type in the table, or the query, it is from, or that of the one column a
        query in brackets gives."""
        if isinstance(column, exp.Subquery):
            return self.types_given_by(column)[0]
        source, place = self._source_and_place(column, scope)
        if isinstance(source, exp.Table):
            return hive_type_name(self._columns_of(source).get(column.name.lower())) or None
        if source is not None:
            return self.types_given_by(source)[place]
        return _type_sqlglot_tells(column)

    def _source_and_place(self, column: exp.Column, scope: Scope
                          ) -> tuple[exp.Expression | None, int | None]:
        """The table, or the query, a column is from, and its place among the columns that query
        gives: None for a table's, and both None where nothing tells what it is from."""
        source = scope.sources.get(column.table)
        if isinstance(source, exp.Table):
            return source, None
        if isinstance(source, Scope) and isinstance(source.expression, _QUERIES):
            names = [name.lower() for name in source.expression.named_selects]
            if column.name.lower() in names:
                return source.expression, names.index(column.name.lower())
        return None, None

    def reads_an_untold_type(self, query: exp.Expression, place: int) -> bool:
        """Whether the column a query gives at `place` reads, itself or through another query, a
        table's column whose type isn't told."""
        query = query.unnest()
        if place >= len(query.selects):
            return False  # A UNION of SELECTs with more and fewer columns, which Hive refuses.
        if (id(query), place) not in self.untold:
            if isinstance(query, exp.SetOperation):
                found = any(self.reads_an_untold_type(side, place)
                            for side in (query.this, query.expression))
            else:
                found = any(self._is_untold(column)
                            for column in query.selects[place].find_all(exp.Column))
            self.untold[id(query), place] = found
        return self.untold[id(query), place]

    def _is_untold(self, column: exp.Column) -> bool:
        """Whether a column is one whose type isn't told, or a query's that reads one."""
        scope = self.scopes.get(id(column.find_ancestor(exp.Select)))
        if scope is None:
            return False
        source, place = self._source_and_place(column, scope)
        if isinstance(source, exp.Table):
            return self._columns_of(source).get(column.name.lower()) == ""
        return source is not None and self.reads_an_untold_type(source, place)

    def _columns_of(self, table: exp.Table) -> dict[str, str]:
        """A table's columns and their types; none for one not known, or one named without its
        database where two databases have one of its name."""
        if table.db:
            return self.types.get(f"{table.db}.{table.name}".lower(), {})
        same = [columns for name, columns in self.types.items()
                if split_table_name(name)[1] == table.name.lower()]
        return same[0] if len(same) == 1 else {}

    def _type_of_the_one_picked(self, value: exp.Expression, scope: Scope) -> str | None:
        """The type of a value picked from several, as a CASE picks one."""
        picked = _values_picked_from(value)
        types = [self.type_of(each, scope) for each in picked]
        decimals = [kind for kind in types if (kind or "").startswith("decimal")]
        for each, kind in zip(picked, types, strict=True):
            if decimals and self._may_be_a_typed_fraction(each, kind, scope, decimals[0]):
                return None
        if isinstance(value, (exp.Greatest, exp.Least)):
            # Hive compares numbers and text, and numbers and days, by rules of their own.
            words = {(kind or "").partition("(")[0] for kind in types}
            if len(words) > 1 and not words <= set(NUMBER_RANKS):
                return None
        return _type_together(types)

    def _type_of_a_calculation(self, value: exp.Expression, scope: Scope) -> str | None:
        """The type of a +, -, *, / or %."""
        sides = [value.this, value.expression]
        left, right = [self.type_of(each, scope) for each in sides]
        if (self._may_be_a_typed_fraction(sides[0], left, scope, right)
                or self._may_be_a_typed_fraction(sides[1], right, scope, left)):
            return None
        symbol = _CALCULATIONS[type(value)]
        if any(map(_is_a_number_typed_with_a_point, sides)):
            kind = type_beside_a_typed_decimal(symbol, left, right)
        else:
            kind = calculated_type(symbol, left, right)
        if isinstance(value, exp.Mod) and (kind or "").startswith("decimal"):
            return None  # Its digits follow a rule of their own.
        # Hive counts the digits of a whole number typed in, not those of its type.
        if (kind or "").startswith("decimal") and any(map(_is_a_whole_number_typed, sides)):
            return None
        return kind

    def _type_of_a_function(self, value: exp.Expression, scope: Scope) -> str | None:
        """The type of a SUM, an AVG, a MIN or a MAX, of a number rounded or with its sign
        changed, or of a TRUNC, by the type it reads."""
        read = value.this
        if isinstance(read, exp.Distinct):
            [read] = read.expressions
        kind = self.type_of(read, scope)
        if kind is None or kind == _NULLS_TYPE:
            return None
        if isinstance(value, exp.TimestampTrunc):
            # Hive's TRUNC gives a day's month as text, and cuts a number to fewer digits.
            return "string" if is_text_or_day(kind) else None
        if isinstance(value, tuple(_AGGREGATES)):
            return aggregate_type(type(value).__name__, kind)
        return _type_of_one_number(value, kind)

    def _may_be_a_typed_fraction(self, side: exp.Expression, kind: str | None, scope: Scope,
                                 beside: str | None) -> bool:
        """Whether a side of a calculation, or one of the values a CASE picks from, of type
        `kind`, is told as a double beside a decimal, and may be worked out from a fraction
        typed in, which Hive reads as a decimal. A table's own column and a CAST are doubles."""
        side = side.unnest()
        if (not (beside or "").startswith("decimal") or isinstance(side, exp.Cast)
                or kind != "double"):
            return False
        return not (isinstance(side, exp.Column)
                    and isinstance(scope.sources.get(side.table), exp.Table))

    def longest_text(self, value: exp.Expression, scope: Scope) -> int | None:
        """How many letters the longest text a value of the SELECT `scope` is of can have, as a
        bigint has 20 at most; None where nothing says."""
        value = value.unnest()
        longest = _length_by_its_function(value)
        if longest is not None:
            return longest
        if isinstance(value, _PICKS_ONE):
            lengths = [self.longest_text(each, scope) for each in _values_picked_from(value)]
            return None if None in lengths else max(lengths, default=0)
        if isinstance(value, exp.Cast) and value.to.is_type("text"):
            return self.longest_text(value.this, scope)
        return longest_text(self.type_of(value, scope))


# The most letters of what each of these gives, as a year has 4 and a quarter 1.
_LENGTHS_OF_PARTS = {
    exp.Year: 4, exp.Quarter: 1, exp.Month: 2, exp.WeekOfYear: 2, exp.Day: 2, exp.DayOfMonth: 2,
    exp.Hour: 2, exp.Minute: 2, exp.Second: 2}
# The letters of each part of a DATE_FORMAT's pattern, as sqlglot writes it: %Y%m for yyyyMM.
_LENGTHS_OF_PATTERNS = {"Y": 4, "y": 2, "m": 2, "d": 2, "H": 2, "M": 2, "S": 2}
_PART_OF_A_PATTERN = re.compile(r"%(\w)(?:strict)?|.", re.DOTALL)


def _length_by_its_function(value: exp.Expression) -> int | None:
    """How many letters a value has at most by what gives it, as SUBSTR(x, 1, 10) gives 10 and
    a text typed in has its own; None where only its type tells."""
    if isinstance(value, exp.Null):
        return 0
    if isinstance(value, exp.Literal) and value.is_string:
        return len(value.this)
    length = value.args.get("length") if isinstance(value, exp.Substring) else None
    if isinstance(length, exp.Literal) and length.is_int:
        return int(length.this)
    pattern = value.args.get("format") if isinstance(value, exp.TimeToStr) else None
    if isinstance(pattern, exp.Literal):
        parts = [_LENGTHS_OF_PATTERNS.get(part[1]) if part[1] else 1
                 for part in _PART_OF_A_PATTERN.finditer(pattern.this)]
        return None if None in parts else sum(parts)
    return _LENGTHS_OF_PARTS.get(type(value))


def _values_picked_from(value: exp.Expression) -> list[exp.Expression]:
    """The values one of `_PICKS_ONE` picks from: a CASE's after each THEN and ELSE."""
    if isinstance(value, exp.Case):
        picked = [each.args["true"] for each in value.args["ifs"]]
        picked.append(value.args.get("default"))
    elif isinstance(value, (exp.If, exp.Nvl2)):
        picked = [value.args["true"], value.args.get("false")]
    else:
        picked = [value.this, *value.expressions]
    return [each for each in picked if each is not None]


def sized_casts(statement: BatchStatement, types: dict[str, dict[str, str]]
                ) -> list[tuple[exp.Cast, bool]]:
    """Each CAST of a write's query to VARCHAR(n) or CHAR(n), and whether it may cut a value it
    is given, one of more than n letters, by the tables' `types`; none where sqlglot can't type
    the query."""
    typed = _typed_query(statement, types, names_proposed=True)
    if typed is None:
        return []
    typer, found = _HiveTyper(typed, types), []
    for cast in typed.find_all(exp.Cast):
        scope = typer.scopes.get(id(cast.find_ancestor(exp.Select)))
        if cuts_text(cast) and scope is not None:
            longest = typer.longest_text(cast.this, scope)
            found.append((cast, longest is None or longest > letters_kept(cast)))
    return found


def letters_kept(cast: exp.Cast) -> int:
    """The n of a CAST to VARCHAR(n) or CHAR(n)."""
    return int(cast.to.expressions[0].name)


def _type_of_one_number(value: exp.Expression, read: str) -> str | None:
    """The type of a number of type `read` rounded, or with its sign changed. Hive reads a text
    as a double, and FLOOR and CEIL give a bigint. None for a decimal rounded, which gets
    digits of its own."""
    kind = calculated_type("+", read, read)
    if (kind or "").startswith("decimal"):
        return read if isinstance(value, (exp.Neg, exp.Abs)) else None
    if isinstance(value, (exp.Ceil, exp.Floor)) and kind is not None:
        return "bigint"
    if isinstance(value, exp.Abs) and kind in ("tinyint", "smallint"):
        return "int"
    return kind


def _type_alone(value: exp.Expression) -> str | None:
    """The type of a value that is the same whatever it reads, as a CAST's, a count's or a
    typed one's."""
    if isinstance(value, exp.Cast):
        return type_with_its_sizes(sql_text(value.to))
    if isinstance(value, exp.Literal) and value.is_int:
        return _type_of_a_whole_number(int(value.this))
    if is_typed_decimal(value):
        return type_of_a_typed_decimal(value.this)
    if isinstance(value, (exp.Quantile, exp.ApproxQuantile)):
        # One percentile of whole numbers may fall between two of them; several are an array.
        return "double" if isinstance(value.args.get("quantile"), exp.Literal) else None
    return _TYPES_WHATEVER_READ.get(type(value)) or _type_sqlglot_tells(value)


def _is_a_number_typed_with_a_point(side: exp.Expression) -> bool:
    """is_typed_decimal of a side of a calculation, in brackets or with a sign as it is."""
    side = side.unnest()
    return is_typed_decimal(side.this.unnest() if isinstance(side, exp.Neg) else side)


def _is_a_whole_number_typed(side: exp.Expression) -> bool:
    side = side.unnest()
    return isinstance(side, exp.Literal) and side.is_int


def _type_of_a_whole_number(number: int) -> str | None:
    """The type Hive gives a whole number typed in: an int, or a bigint past an int's range;
    None past that, where it is a decimal."""
    for kind, bits in (("int", 32), ("bigint", 64)):
        if -2 ** (bits - 1) <= number < 2 ** (bits - 1):
            return kind
    return None


def _type_together(types: Iterable[str | None], *, stacked: bool = False) -> str | None:
    """The one type Hive gives values together, a NULL going with any."""
    known = [each for each in types if each != _NULLS_TYPE]
    return common_type(known, stacked) if known else _NULLS_TYPE


def _type_sqlglot_tells(value: exp.Expression) -> str | None:
    """The type sqlglot gives a value, by Hive's name for it; None for one with a size, or a
    type that isn't one value."""
    if value.type is None or value.type.expressions:
        return None
    return _HIVE_TYPES.get(value.type.this)


def _typed_query(statement: BatchStatement, types: dict[str, dict[str, str]], *,
                 names_proposed: bool) -> exp.Expression | None:
    """A write's query with each `*` written out and each type sqlglot works out from `types`,
    as typed_selected_columns takes them; None when it can't. A column with no name has Hive's,
    or, with `names_proposed`, the one convert proposes, where it proposes one."""
    query = (statement.tree if statement.kind == QUERY else statement.tree.expression).copy()
    # A WITH written before INSERT hangs on the INSERT: its query reads it all the same.
    if statement.kind != QUERY and statement.tree.args.get("with_"):
        query.set("with_", statement.tree.args["with_"].copy())
    schema: dict[str, dict[str, dict[str, str]]] = {}
    read = {table.name.lower() for table in query.find_all(exp.Table)}
    # A Project may hold hundreds of tables, and sqlglot reads each type it is given.
    named = {name: known for name, known in types.items()
             if split_table_name(name)[1].lower() in read}
    # sqlglot adds a struct's fields to a `*` beside the LATERAL VIEW that explodes them. Hive
    # gives the struct alone, so there sqlglot isn't told which columns hold one.
    hides_structs = any(select.args.get("laterals") for select in _selects_with_a_star(query))
    for name, known in (named or types).items():
        database, table = split_table_name(name)
        columns: dict[str, str] = {}
        for column, kind in known.items():
            if not kind or (hides_structs and "struct<" in kind.lower()):
                kind = _UNTOLD
            columns[column] = kind
        schema.setdefault(database, {})[table] = columns
    try:
        if names_proposed:
            naming = _ColumnNaming({}, None)
            for scope in traverse_scope(query):
                naming.name_in(scope)
        _name_columns_as_hive_does(query)
        return typed_hive(query, schema)
    # Hive sqlglot reads but can't qualify, such as a column its schema lacks, may raise a
    # KeyError or ValueError of its own: the types are then left untold, as for any error.
    except (sqlglot.errors.SqlglotError, KeyError, ValueError):
        return None


# sqlglot's word for a type nothing tells: a `*` still gives the column.
_UNTOLD = "unknown"


def _name_columns_as_hive_does(query: exp.Expression) -> None:
    """Give each column of a query, and of each query in it, the name Hive gives it with AS.
    sqlglot names one that has none otherwise, a CAST by the column it reads."""
    for select in list(query.find_all(exp.Select)):
        named = []
        for place, item in enumerate(select.expressions):
            if not isinstance(item, (exp.Alias, exp.Aliases)) and not is_star(item):
                name = exp.to_identifier(_hive_name(item, place))
                item = exp.Alias(this=item, alias=name)
            named.append(item)
        select.set("expressions", named)


def insert_partitions(statement: BatchStatement) -> list[str]:
    """The columns an INSERT's PARTITION(...), or the PARTITIONED BY (...) of a CREATE ... AS,
    names, in order: none for another statement."""
    if statement.kind == CREATE_AS:
        columns = []
        for each in statement.tree.find_all(exp.PartitionedByProperty):
            columns += [column.name.lower() for column in each.this.expressions]
        return columns
    if statement.kind != INSERT:
        return []
    partition = target_of(statement.tree).args.get("partition")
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
                  and other.kind in kinds and not is_among(other, later)]
        if len(writes) != 1 or writes[0] is not each or not readers_after(statements, each):
            continue
        if each.kind == INSERT:
            if later and _is_foldable_insert(each):
                found[each.table] = KEEP
            continue
        scratch = each.note == TEMPORARY or _is_dropped_after(statements, each)
        found[each.table] = FOLD if scratch else KEEP
    return found


def is_among(statement: BatchStatement, statements: list[BatchStatement]) -> bool:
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
    CREATE, or one holding a CTE of a name the fold needs, is kept, and its note says why. Its
    query keeps the value each variable had when it ran. The tables folded, and those kept that
    it couldn't fold."""
    folded, unfoldable = [], []
    if found is None:
        found = staging_tables(statements)
    for table, proposed in reversed(found.items()):
        if choices.get(table, proposed) != FOLD:
            continue
        later = writes_after_their_readers(statements, table)
        writer = next(each for each in statements if each.table == table
                      and each.kind in (CREATE_AS, INSERT)
                      and not is_among(each, later))
        readers = [each for each in readers_after(statements, writer)
                   if each.kind != NOTHING and not is_among(each, later)]
        query = writer.tree.expression
        if not all(_is_foldable_into(reader, table, query) for reader in readers):
            writer.note = KEPT
            unfoldable.append(table)
            continue
        own_values = values_set_before(statements, writer)
        known = known_table(statements, table)
        for reader in readers:
            rows = rows_folded_into(reader, writer, own_values,
                                    values_set_before(statements, reader), known)
            for reads in _reads_by_reader(reader, table, database):
                fold_rows_into(reader, reads, rows, database)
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


def _reads_by_reader(statement: BatchStatement, table: str, database: str
                     ) -> list[list[exp.Table]]:
    """Each read of a table in a statement, those of one folded into it apart: a view gives
    each the rows its tables hold then."""
    reads: dict[int | None, list[exp.Table]] = {}
    for each in tables_named(statement.tree):
        if full_table_name(each, database) == table:
            reads.setdefault(each.meta.get(READ_AT), []).append(each)
    return list(reads.values())


def _is_foldable_into(reader: BatchStatement, table: str, query: exp.Expression) -> bool:
    """Whether a statement can take a staging table's query as CTEs of its own: an INSERT, a
    CREATE ... AS or a query that writes a table, as a Final query does, sqlglot read and can
    write again, holding no CTE of the table's name, nor of one the query's own WITH names."""
    is_a_write = isinstance(reader.tree, (exp.Insert, exp.Create))
    if not is_a_write and reader.kind != QUERY:
        return False
    if not can_be_written(query) or not can_be_written(reader.tree):
        return False
    needed = {split_table_name(table)[1]} | {cte.alias_or_name.lower()
                                             for cte in query.find_all(exp.CTE)}
    return all(cte.alias_or_name.lower() not in needed for cte in reader.tree.find_all(exp.CTE))


def fold_rows_into(reader: BatchStatement, reads: list[exp.Table], rows: exp.Insert,
                   database: str) -> None:
    """Make the rows a table holds, `rows`' query, a CTE of a statement that reads it: its own
    WITH's first, then itself, named for the table, which each of `reads` now reads; and what
    the statement reads, again. A name the statement's CTEs have already is numbered."""
    short = reads[0].name.lower()
    tree = reader.tree
    read_at, rows = reads[0].meta.get(READ_AT), rows.copy()
    for table in rows.find_all(exp.Table) if read_at is not None else []:
        table.meta.setdefault(READ_AT, read_at)
    taken = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    name, number = short, 1
    while name in taken:
        number += 1
        name = f"{short}_{number}"
    folded_names = {cte.alias_or_name.lower() for cte in rows.find_all(exp.CTE)}
    read_here = [id(each) for each in reads]
    others = [table for table in tables_named(tree) if id(table) not in read_here]
    _tell_apart_from_ctes([*others, *tables_named(rows)], {name, *folded_names}, database)
    for each in reads:
        alias = each.args.get("alias")
        _keep_its_short_name(each)
        if alias is None and name != short:
            alias = exp.TableAlias(this=exp.to_identifier(short))
        each.replace(exp.Table(this=exp.to_identifier(name), alias=alias))
    query = rows.expression.copy()
    number = 2
    while {f"{each}_{number}" for each in folded_names} & {*taken, name}:
        number += 1
    own = _ctes_taken_off(rows, query, {*taken, name}, number)
    for each in [query, *(cte.this for cte in own)]:
        _name_subqueries_apart(each, tree, short)
    cte = exp.CTE(this=query, alias=exp.TableAlias(this=exp.to_identifier(name)))
    # An INSERT holds its own WITH, as Hive writes it before INSERT; a CREATE ... AS, its
    # query; a query, itself.
    holder = tree.expression if isinstance(tree, exp.Create) else tree
    key = _with_key(holder)
    earlier = holder.args.get(key)
    if isinstance(tree, exp.Insert) and earlier is None:
        earlier = tree.expression.args.get(_with_key(tree.expression))
        tree.expression.set(_with_key(tree.expression), None)
    holder.set(key, exp.With(expressions=[*own, cte,
                                          *(earlier.expressions if earlier else [])]))
    # A query writes no table of its own to leave out of what it reads.
    writes = None
    if reader.kind != QUERY:
        writes = reader.table
    reader.reads = tables_it_reads(tree, writes, database)


def _tell_apart_from_ctes(tables: list[exp.Table], ctes: set[str], database: str) -> None:
    """Have each table with no Database written that is named as a CTE to come name its own, so
    the statement still reads the table."""
    for table in tables:
        if not table.db and table.name.lower() in ctes:
            _keep_its_short_name(table)
            table.set("db", exp.to_identifier(database))


def earlier_in_script(statements: list[BatchStatement], statement: BatchStatement
                      ) -> list[BatchStatement]:
    """The statements before one in the same script."""
    return [each for each in statements[:statements.index(statement)]
            if each.script == statement.script]


def values_set_before(statements: list[BatchStatement], statement: BatchStatement
                      ) -> dict[str, str]:
    """The value each SET line before a statement, in its script, gives, by its namespace and
    name, each variable it reads filled in."""
    values: dict[str, str] = {}
    for each in earlier_in_script(statements, statement):
        setting = variable_set(each.text) if each.kind == SETTING else None
        if setting is not None:
            values[setting[0]] = with_variables_filled_in(setting[1], values)
    return values


def with_own_values(text: str, write: BatchStatement, holder: BatchStatement,
                    own: dict[str, str], holders_values: dict[str, str]) -> str:
    """A write's Hive as it goes into the write of another, `holder`, whose SET lines are sent
    first: each of its `own` values, as values_set_before gives them, that `holders_values`
    has otherwise is written in. Refused where only the other's script gives a variable it
    reads a value by then."""
    for name, written in hive_variables_in(text).items():
        if name not in own and name in holders_values:
            raise ConversionRefused(
                f"{write.where()} reads {written}, which no line above it in {write.script} "
                f"sets. In one write() with {holder.where()}, it would take the value "
                f"{holder.script} sets", what=f"can't put the writes at {holder.where()} and "
                f"{write.where()} in one Statement",
                fix=f"In a copy of {write.script}, add a SET {name}=... line above that "
                "one, with the value it runs with. Then convert the copies")
    return with_variables_filled_in(text, {name: value for name, value in own.items()
                                           if holders_values.get(name) != value})


def rows_folded_into(holder: BatchStatement, write: BatchStatement, own: dict[str, str],
                     holders_values: dict[str, str], known: Description | None) -> exp.Insert:
    """A write's rows as an INSERT to fold into another's, `holder`, with the values its own
    script gave it, as with_own_values writes them in; and, for an INSERT, marked to be cut to
    the types of the table it fills, `known`, where its CREATE or DESCRIBE gives them
    (cut_folded_rows)."""
    rows = query_written(write)
    text = tags_as_written(sql_text(rows))
    filled = with_own_values(text, write, holder, own, holders_values)
    if filled != text:
        rows = with_marks_of(filled, rows)
    if write.kind == INSERT and known is not None:
        rows.expression.unnest().meta[_CUT_TO] = {
            column: type_with_its_sizes(kind) for column, kind in known.columns.items()
            if kind and is_ordered(kind)}  # Hive casts nothing to an array, a map or a struct.
    return rows


def cut_folded_rows(piece: BatchStatement, types: dict[str, dict[str, str]]) -> None:
    """Have a CAST cut each value of a staging table folded into a write as the table's own type
    cut it, as a BIGINT made 3 of 3.75. A value told, by `types`, each table's columns by its
    name, to be of that type already gets none, so the Hive stays small."""
    folded = [query for query in piece.tree.find_all(exp.Query) if query.meta.get(_CUT_TO)]
    typed, parts = _typed_parts(piece, folded, types)
    typer = _HiveTyper(typed, types) if typed is not None else None
    for query in folded:
        cut_to = query.meta.pop(_CUT_TO)
        part = parts.get(id(query), query)
        names = [name.lower() for name in output_names(part)]
        own = typer.types_before_a_cut(part) if typer is not None else []
        if len(own) != len(names):
            own = [None] * len(names)
        casts = {name: cut_to[name] for name, kind in zip(names, own, strict=True)
                 if name in cut_to and kind not in (cut_to[name], _NULLS_TYPE)}
        if casts:
            _cast_columns(query, names, casts, piece.tree)


def keep_each_writes_types(pieces: list[BatchStatement], known: Description | None,
                           types: dict[str, dict[str, str]]) -> None:
    """Have the writes one write() holds give each value as the script's own INSERTs did: cut to
    a staging table's types where one is folded in, and to the table's, `known`, where the
    writes are stacked."""
    for piece in pieces:
        cut_folded_rows(piece, types)
    cast_stacked_values(pieces, known, types)


def cast_stacked_values(pieces: list[BatchStatement], known: Description | None,
                        types: dict[str, dict[str, str]]) -> None:
    """Have each of the INSERTs one write() stacks give a value as the type of its column in
    `known`, where the UNION ALL's one type wouldn't hold each: in its script each INSERT casts
    its own values to the table's."""
    given = types_given_by_place(pieces, known, types)
    cut = columns_a_stack_cuts(pieces, given)
    if known is None or not cut:
        return
    for piece, own in zip(pieces, given, strict=True):
        query = query_of(piece)
        names = [name.lower() for name in output_names(query)]
        if "" in names or len(set(names)) < len(names):
            continue
        casts = {}
        for name, (column, kind) in zip(names, own.items(), strict=True):
            its_type = type_with_its_sizes(known.columns[column])
            if column in cut and kind not in (its_type, _NULLS_TYPE):
                casts[name] = its_type
        if casts:
            _cast_columns(query, names, casts, piece.tree)


def columns_a_stack_cuts(pieces: list[BatchStatement], given: list[dict[str, str | None]], *,
                         only_told: bool = False) -> set[str]:
    """The columns of the table several INSERTs fill whose values a UNION ALL of the INSERTs
    gives a type that holds one of them only in part, by the types each INSERT gives, `given`.
    One beside a decimal whose own type nothing tells may be one too, but with `only_told`."""
    cut = set()
    for column in given[0] if len(given) == len(pieces) > 1 else {}:
        kinds = [own.get(column) for own in given]
        told = [kind for kind in kinds if kind and kind != _NULLS_TYPE]
        is_untold_beside_a_decimal = None in kinds and not only_told and any(
            kind.startswith("decimal") for kind in told)
        if len(told) > 1 and stack_cuts(told) or is_untold_beside_a_decimal:
            cut.add(column)
    return cut


def types_given_by_place(pieces: list[BatchStatement], known: Description | None,
                          types: dict[str, dict[str, str]]) -> list[dict[str, str | None]]:
    """The type each of several INSERTs gives each column of the table they fill, but its
    partition columns, by the column's name in `known`, as Hive fills a table by place: None
    for one nothing tells. Fewer than `pieces` where one's can't be told so."""
    given: list[dict[str, str | None]] = []
    if known is None:
        return given
    own = [name for name in known.columns if name not in known.partitioned_by]
    for piece in pieces:
        if piece.kind != INSERT:
            break
        typed = _typed_query(piece, types, names_proposed=True)
        kinds = _HiveTyper(typed, types).types_given_by(typed) if typed is not None else []
        rest = len(known.partitioned_by) - len(static_partition(piece))
        if not kinds or len(kinds) != len(own) + rest:
            break
        given.append(dict(zip([*own, *known.partitioned_by[:rest]], kinds, strict=True)))
    return given


def _cast_columns(query: exp.Expression, names: list[str], casts: dict[str, str],
                  tree: exp.Expression) -> None:
    """Have a query of a write's `tree` give each column `casts` names, of its `names`, as the
    type it has there: by a CAST in its SELECT, or, where which rows it gives may depend on the
    value before, as with DISTINCT, in a SELECT around it."""
    if not _can_be_cast_in_place(query):
        query = _put_a_select_around(query, names, tree)
    items = []
    for name, item in zip(names, query.expressions, strict=True):
        if name in casts:
            kind = hive_type_tree(casts[name])
            item = exp.alias_(exp.Cast(this=item.unalias().copy(), to=kind), name_in_hive(name))
        items.append(item)
    query.set("expressions", items)


def _put_a_select_around(query: exp.Expression, names: list[str], tree: exp.Expression
                         ) -> exp.Select:
    """Put a SELECT of each column of a query, its `names`, in the query's place in `tree`, the
    query a subquery of it, named as nothing else there is."""
    taken = {each.alias_or_name.lower()
             for each in tree.find_all(exp.Table, exp.Subquery, exp.CTE)}
    alias, number = "filled", 1
    while alias in taken:
        number += 1
        alias = f"filled_{number}"
    around = exp.select(*[exp.column(name_in_hive(name), table=alias) for name in names])
    query.replace(around)
    subquery = exp.Subquery(this=query, alias=exp.TableAlias(this=exp.to_identifier(alias)))
    return around.from_(subquery, copy=False)


def _can_be_cast_in_place(query: exp.Expression) -> bool:
    """Whether a CAST of a SELECT's values changes them alone, and not which rows it gives."""
    if not isinstance(query, exp.Select):
        return False  # A UNION's branches have one type together, before the table's.
    if any(query.args.get(clause) for clause in ("distinct", "having", *_SORTS)):
        return False
    group = query.args.get("group")
    if group is not None and _numbers_of_places(group):
        return False
    return not any(is_star(item) or item.find(exp.UDTF) for item in query.expressions)


def query_of(write: BatchStatement) -> exp.Expression | None:
    """The query of a write: an INSERT's, a CREATE ... AS's, or the one it is; None for one
    sqlglot can't read."""
    if write.tree is None or write.kind == QUERY:
        return write.tree
    return write.tree.expression


# A SELECT longer than this is left to the reader, in a refusal that shows one to write.
_SHORT_SELECT = 200


def select_with_partitions(write: BatchStatement, partitions: list[str]) -> str:
    """The SELECT of an INSERT, as Hive, with each of `partitions` it gives a value as a column
    after its own; "" for a query of another kind, or a long one."""
    query = query_of(write)
    if not isinstance(query, exp.Select) or write.tree.args.get("with_") is not None:
        return ""
    select, fixed = query.copy(), static_values(write.tree)
    for column in partitions:
        if column in fixed:
            select.append("expressions", _as_a_column(column, fixed[column]))
    if not can_be_written(select):
        return ""
    written = tags_as_written(sql_text(select))
    return written if len(written) <= _SHORT_SELECT else ""


def query_written(write: BatchStatement) -> exp.Insert:
    """A write as an INSERT of its query, the Partition it fixes too, each table it reads
    marked as read by it, so a statement its query is folded into reads each as it did. What a
    view reads isn't marked: it is read when the view is."""
    tree = write.tree.copy()
    for table in tree.find_all(exp.Table):
        if not is_a_view(write):
            table.meta.setdefault(READ_AT, id(write))
        table.meta.pop(SETTLED, None)
    if isinstance(tree, exp.Insert):
        return tree
    query = tree.expression if isinstance(tree, exp.Create) else tree
    return _insert_of(exp.to_table(write.table), query, insert_partitions(write))


def _insert_of(table: exp.Table, query: exp.Expression, partitions: list[str]) -> exp.Insert:
    """An INSERT OVERWRITE of a query, each of `partitions` filled from its rows."""
    if partitions:
        table.set("partition", exp.Partition(
            expressions=[exp.column(name_in_hive(name)) for name in partitions]))
    return exp.Insert(this=table, expression=query, overwrite=True)


def with_marks_of(hive: str, marked: exp.Insert) -> exp.Insert:
    """An INSERT's Hive, read, each table and query marked as the same one in `marked` is, the
    INSERT it was before its SET values were written in."""
    [tree] = trees_of(hive)
    kinds = (exp.Table, exp.Query)
    for part, was in zip(tree.find_all(*kinds), marked.find_all(*kinds), strict=True):
        part.meta.update(was.meta)
    return tree


def _name_subqueries_apart(query: exp.Expression, reader: exp.Expression, short: str) -> None:
    """Have each subquery of a staging table's query that is named as one of the reader's is,
    such as u, named for the table too, u_<short>, and each column read from it: a statement's
    Derived tables need names of their own (Toolbox 8.11, ticket 03, which folds a view, often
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
            proposed += [table for table in tables_it_reads(branch, None, database)
                         if table in refilled]
        # A staging table the CTEs read, which the new rows read in turn.
        for cte in _ctes_of(each.tree).values():
            if any(_reads_cte(branch, cte.alias_or_name) for branch in new_rows):
                proposed += [table for table in tables_it_reads(cte.this, None, database)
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
        each.tree_with_history = each.tree.copy()
        _leave_the_new_rows(keeper)
        _without_unread_ctes(each.tree)
        each.tree = _without_pass_throughs(each.tree)
        each.reads = tables_it_reads(each.tree, each.table, database)
        each.newest = NewestVersion(keeper.key, keeper.version, keeper.why)


def read_history_again(write: BatchStatement, database: str) -> None:
    """Give a Newest-version write its script's whole query back, which reads the rows its
    table holds."""
    write.tree, write.newest = write.tree_with_history, None
    write.reads = tables_it_reads(write.tree, write.table, database)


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
                       if statement.table in tables_it_reads(branch, None, database)]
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
            if full_table_name(table, converter.database) == full:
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
        was = _names_a_table_can_hold(items)
        shown = [item.copy() for item in items]
        self.rename_reads(scope)
        prefix = _key_prefix(scope)
        if prefix is None or any(is_star(item) for item in items):
            return
        target = None
        if scope.is_root and self.target is not None and len(self.target) == len(items):
            target = self.target
        to_name = {place for place, item in enumerate(items)
                   if _is_to_be_named(item, was[place], place, target)}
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
        written = sql_text(shown) if can_be_written(shown) else _piece_not_written(shown)
        self.columns.append(NamedColumn(key, written, name, decision))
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


def _own_name(item: exp.Expression) -> str:
    """The name a value of a SELECT gives its column (own_name), but "" for a bare Script tag,
    read as a name in backticks: Hive is sent the value it stands for."""
    name = own_name(item)
    return "" if tag_name(name) is not None else name


def _hive_name(item: exp.Expression, place: int) -> str:
    """The name Hive gives a column a SELECT gives at `place` (hive_name), but _c and its place
    for a bare Script tag."""
    if tag_name(own_name(item)) is not None:
        return f"_c{place}"
    return hive_name(item, place)


def _names_a_table_can_hold(items: list[exp.Expression]) -> list[str]:
    """The name of each column a SELECT gives, as _hive_name gives it, but for a struct's field
    or a column in brackets whose name another column beside it has too, as the two of
    tags[0].owner, tags[1].owner: a table holds a name once, so it goes by its place, as one
    with no name."""
    own = [_own_name(item).lower() for item in items]
    names = []
    for place, item in enumerate(items):
        if own.count(own[place]) > 1 and not isinstance(item, (exp.Alias, exp.Column)):
            names.append(f"_c{place}")
        else:
            names.append(_hive_name(item, place))
    return names


def _is_to_be_named(item: exp.Expression, name: str, place: int,
                    target: list[str] | None) -> bool:
    """Whether a column a SELECT gives at `place`, by `name`, is one to name: a calculation
    with no name; or, where the query fills a known table's columns, `target`, by place, a
    struct's field or a column in brackets of another name than its place there, or a column of
    a table it reads that has no name of its own, as its _c1."""
    if isinstance(item, exp.Alias):
        return False
    if isinstance(item, exp.Column) and _own_name(item):
        return target is not None and bool(UNNAMED_NAME.fullmatch(name))
    if target is not None and name.lower() != target[place].lower():
        return True
    return name == f"_c{place}"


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
