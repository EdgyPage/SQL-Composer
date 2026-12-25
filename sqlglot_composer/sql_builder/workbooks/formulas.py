"""Each formula of a Formula workbook's Table written as Hive, by Copilot file 11's rules
(Toolbox 8.9, ticket 04; ADR 0016).

A formula is read as the workbook saves it, `=job_runs[[#This Row],[duration_mins]]/60`, or as
a person types it, `=[@duration_mins]/60`, into a small tree of its parts (`read_formula`, in
`workbooks/formula_reader.py`). Each part is then written as sqlglot's tree of the Hive that
file 11's rule with its ID gives: converted (F1 to F10, I1 to I6, V1, V2), converted with its
mark (M1 to M5), or refused (X1), NULL in its place and named, with the names in the Hive
written as N1 and N2 say.
`table_query` writes one Table's SELECT: each typed column read from what the Table reads, each
formula column by its rule, and each lookup and total it needs as a join.

`workbooks/hive.py` gives each piece its role and puts each final together from these. Each
function a formula calls is written by its entry in the Book's `functions`, which starts as
`FUNCTIONS` here: a file adding more (file 23's whole-column totals, GETPIVOTDATA) gives its
own entries, which `workbooks/hive.py` puts beside these.
"""

from __future__ import annotations

import datetime
import functools
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from operator import eq, ge, gt, le, lt, ne

from sqlglot import exp

from ..core.shared import in_words
from .formula_reader import (
    AnyOf,
    Call,
    CellAddress,
    Constant,
    FormulaPart,
    Name,
    Negative,
    Omitted,
    Operation,
    Percent,
    Refused,
    Slip,
    TablePart,
    ThisRow,
    WholeColumn,
    WholeTable,
    parts_of,
    read_formula,
)
from .reader import POWER_QUERY, TYPED, Column, Piece, Table, Workbook, is_formula
from ..core.trees import plain_name
from ..core.writing import read_hive, sql_text

# What a Note is, in Copilot file 15's map's words.
WRITTEN_IN = "written in"
TYPED_OVER = "typed over"
MARK = "mark"
REFUSED = "refused"
LEFT_ALONE = "left alone"
TO_FILL_IN = "to fill in"
EXCEL_TABLE = "Excel Table"
# The line SQL Builder writes on a workbook's Power Query sheet for each Table whose rows it
# worked out itself, before that Table's name.
WORKED_OUT_LABEL = "Rows worked out by SQL Builder, not by Excel (keep this line): "
# What a Power Query sheet says of a drawing of several lines, before their names and before the
# name of the one saved.
LINES_LABEL = "Lines drawn in SQL Builder, in order (keep this line): "
SAVED_LINE_LABEL = "The line SQL Builder saves (keep this line): "
# The two Tables of settings a Formula workbook holds (file 15's P10), by their names.
PARAMETERS = "Parameters"
KEYS = "Keys"
# A name file 11's N1 keeps as it is: letters, digits and `_`.
PLAIN_NAME = re.compile(r"[A-Za-z0-9_]+")
# A date written in a cell as text: ISO, as 2026-09-24, or 8 digits, as 20260911 (file 11's M3).
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
TEXT_DATE = re.compile(r"(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])")
COMPARISONS = {"=": exp.EQ, "<>": exp.NEQ, "<": exp.LT, ">": exp.GT, "<=": exp.LTE,
               ">=": exp.GTE}
# Each comparison as it reads with its two sides swapped: `5 < v` is `v > 5`.
SWAPPED = {"=": "=", "<>": "<>", "<": ">", ">": "<", "<=": ">=", ">=": "<="}
ARITHMETIC = {"+": exp.Add, "-": exp.Sub, "*": exp.Mul, "/": exp.Div}
# How tightly each of Hive's operators holds its sides, so a side is bracketed only where it
# must be: `(a + b) * c`, never `a + (b * c)`.
PRECEDENCE = {exp.Or: 1, exp.And: 2, exp.Not: 3, exp.EQ: 4, exp.NEQ: 4, exp.LT: 4, exp.GT: 4,
              exp.LTE: 4, exp.GTE: 4, exp.Is: 4, exp.Like: 4, exp.In: 4, exp.Add: 5,
              exp.Sub: 5, exp.Mul: 6, exp.Div: 6, exp.Neg: 7}
# The last p1 letters of p0, the whole of a shorter text and none for 0, as RIGHT (F5) and
# Text.End (file 12's Q7) give them: Hive's SUBSTR(x, -n) gives empty text for a shorter one,
# and the whole text for 0.
LAST_LETTERS = "REVERSE(SUBSTR(REVERSE(p0), 1, p1))"
# The functions file 11's X1 refuses by name, with why.
NAMED_REFUSALS = {
    "INDIRECT": "INDIRECT reads a cell by its address, which a table has no place for",
    "OFFSET": "OFFSET reads cells by their place on the sheet, and a table's rows have none",
    "RAND": "RAND gives a new number each time it is worked out",
    "RANDBETWEEN": "RANDBETWEEN gives a new number each time it is worked out",
    "ROW": "ROW() reads the sheet's row order, and a table's rows have none",
    "ROWS": "ROWS reads the sheet's row order, and a table's rows have none",
    "MEDIAN": "MEDIAN has no Hive here",
    "FILTER": "FILTER spills an array over the sheet",
    "UNIQUE": "UNIQUE spills an array over the sheet",
    "SORT": "SORT spills an array over the sheet",
    "SORTBY": "SORTBY spills an array over the sheet",
    "SEQUENCE": "SEQUENCE spills an array over the sheet",
    "NETWORKDAYS": "NETWORKDAYS needs a calendar of working days",
    "LAMBDA": "a LAMBDA is a function of the workbook's own",
    "LET": "LET names values inside a formula, which the Toolbox doesn't convert",
}
# The -IF(S) forms (file 11's F9), each by the aggregate it is.
# Excel's aggregates, each as Hive's: the one table file 11's -IF(S) forms and file 23's
# whole-column totals (T1) and Total Rows (T2) read.
EXCEL_AGGREGATES = {"SUM": "SUM", "AVERAGE": "AVG", "COUNT": "COUNT", "COUNTA": "COUNT",
                    "MIN": "MIN", "MAX": "MAX", "STDEV.S": "STDDEV_SAMP", "VAR.S": "VAR_SAMP"}
IFS_FORMS = {"SUMIFS": EXCEL_AGGREGATES["SUM"], "COUNTIFS": EXCEL_AGGREGATES["COUNT"],
             "AVERAGEIFS": EXCEL_AGGREGATES["AVERAGE"], "MAXIFS": EXCEL_AGGREGATES["MAX"],
             "MINIFS": EXCEL_AGGREGATES["MIN"], "SUMIF": EXCEL_AGGREGATES["SUM"],
             "COUNTIF": EXCEL_AGGREGATES["COUNT"], "AVERAGEIF": EXCEL_AGGREGATES["AVERAGE"]}
# Excel's date letters in TEXT's format, as Hive's DATE_FORMAT writes them (file 11's F6).
DATE_LETTERS = (("yyyy", "yyyy"), ("yy", "yy"), ("mmmm", "MMMM"), ("mmm", "MMM"),
                ("mm", "MM"), ("m", "M"), ("dddd", "EEEE"), ("ddd", "EEE"), ("dd", "dd"),
                ("d", "d"))


@dataclass(frozen=True)
class Note:
    """One thing a workbook's map names (file 15's Output): its kind, WRITTEN_IN, TYPED_OVER,
    MARK, REFUSED, LEFT_ALONE or TO_FILL_IN; the rule of Copilot file 11, 12 or 15 that gives
    it, such as "M1"; where it is, such as `job_runs[hours]`; and what it is, and why."""

    kind: str
    rule: str
    where: str
    text: str
    # Of a refusal, its reason alone, and the slip it most often is: SQL Builder's words.
    why: str = field(default="", compare=False)
    slip: Slip | None = field(default=None, compare=False)


# --- What a formula reads ------------------------------------------------------------------


@dataclass
class Book:
    """What each formula of a workbook can read: the workbook, the database its sources are in
    (`<database>` for the person to fill in, N1), the function each name calls, how each piece
    is read in a FROM, by its Piece (a source as `<database>.<table>`, a step by its CTE's
    name), what the map names, as it is found, and what each Table's and query's columns hold,
    by their names in the Hive (`table_kinds`)."""

    workbook: Workbook
    database: str
    functions: dict[str, Callable[[Call, Place], exp.Expression]]
    reads: dict[Piece, exp.Expression] = field(default_factory=dict)
    notes: list[Note] = field(default_factory=list)
    kinds: dict[Piece, dict[str, ColumnKind]] = field(default_factory=dict)


@dataclass
class Lookup:
    """A LEFT JOIN of another Table on one of its columns (file 11's F8): its alias, the Table,
    the column matched, and the Hive of this row's key."""

    alias: str
    table: Table
    column: str
    key: exp.Expression


@dataclass
class Totals:
    """A LEFT JOIN of another Table's totals by group (file 11's F9): its alias, the Table,
    each column grouped on with the Hive of this row's value it matches, the WHERE of its
    conditions, and each total, named."""

    alias: str
    table: Table
    keys: list[tuple[str, exp.Expression]]
    where: exp.Expression | None
    totals: list[exp.Alias] = field(default_factory=list)


@dataclass
class RowTotals:
    """A LEFT JOIN of a total worked out for each row of a Table (file 11's I1): its alias, the
    SELECT giving each row's key columns and its total, and those key columns, matched back to
    the row."""

    alias: str
    totals: exp.Select
    keys: list[str]


@dataclass
class PivotJoin:
    """A LEFT JOIN of a PivotTable's rows on the fields a GETPIVOTDATA names, each matched to
    the Hive of the item it names, or a CROSS JOIN where it names none: its alias, the
    `pivot_rows` it joins, the pivot's CTE or the query of one of its totals
    (`workbooks/pivot_hive.py`)."""

    alias: str
    pivot_rows: exp.Expression
    keys: list[tuple[str, exp.Expression]]


@dataclass
class TableQuery:
    """One Table's SELECT as it is written: the Table, the Book, the alias its FROM has, every
    alias taken in it, what its FROM reads, its joins, each formula column's Hive once written
    (None once refused),
    the formula columns being written, for a loop between them, what its map names, and the
    formula columns its FROM has `made` already."""

    table: Table
    book: Book
    alias: str
    taken: set[str]
    base: exp.Expression
    joins: list[Lookup | Totals | RowTotals | PivotJoin] = field(default_factory=list)
    written: dict[str, exp.Expression | None] = field(default_factory=dict)
    writing: list[str] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    made: tuple[str, ...] = ()


@dataclass
class Place:
    """Where one formula is written: its Table's SELECT, its column's header, the marks it has
    made so far, the Table whose whole columns read as one row's cells, inside SUMPRODUCT or an
    -IFS form, whether a blank is read as it is, as inside an -IF(S) form or ISBLANK (M1),
    and the formula columns `is_date` is asking of, for a loop between them."""

    query: TableQuery
    column: str
    marks: list[Note]
    row_table: str = ""
    blank_as_is: bool = False
    columns_asked_if_date: tuple[str, ...] = ()


def tables_of(workbook: Workbook) -> dict[str, Table]:
    """Each Table of the workbook, by its name in lower case, as Excel matches it."""
    found = {}
    for sheet in workbook.sheets:
        for table in sheet.tables:
            found[table.name.lower()] = table
    return found


def table_named(name: str, place: Place) -> Table:
    """The Table a formula names; "" is its own. A name no Table has is refused."""
    if not name:
        return place.query.table
    found = tables_of(place.query.book.workbook).get(name.lower())
    if found is None:
        raise Refused("X1", f"it reads {name}, which is no Table of the workbook")
    return found


def is_own(name: str, place: Place) -> bool:
    return not name or name.lower() == place.query.table.name.lower()


def column_named(table: Table, header: str) -> Column | None:
    """A Table's column by its header, as Excel matches it, whatever its case."""
    for column in table.columns:
        if column.header.lower() == header.lower():
            return column
    return None


def hive_name(name: str) -> str:
    """A Table's or header's name as the Hive writes it: a plain name as it is (N1), any other
    in snake case in brackets, for the person to fill in (N2): `Unit Price` is
    `<unit_price>`."""
    if PLAIN_NAME.fullmatch(name):
        return name
    return "<" + snake_case(name) + ">"


def snake_case(name: str) -> str:
    """A name in snake case, lower case words joined by `_`: `Unit Price` is `unit_price`."""
    return re.sub(r"[^0-9a-z]+", "_", name.lower()).strip("_")


def column_in_hive(header: str) -> str:
    """The column of a database table a header stands for, in lower case: a plain name as it
    is, `_c0` and `run__id` among them (N1), and any other in snake case, as the person fills
    in the brackets `hive_name` puts it in (N2)."""
    if PLAIN_NAME.fullmatch(header):
        return header.lower()
    return snake_case(header)


def identifier(name: str) -> exp.Identifier:
    """The Hive identifier of a name as `hive_name` writes it: in backticks where Hive can't
    take it as it is, such as `select`, but a `<...>` never is, as the person fills it in."""
    written = hive_name(name)
    to_fill_in = written.startswith("<")
    return exp.Identifier(this=written, quoted=not to_fill_in and not plain_name(written))


def column_hive(header: str, alias: str = "") -> exp.Column:
    """A column read by its header, after its table's alias where one is given."""
    if alias:
        return exp.Column(this=identifier(header), table=exp.Identifier(this=alias))
    return exp.Column(this=identifier(header))


def constant_hive(value: object) -> exp.Expression:
    """A value from the workbook as Hive: NULL, TRUE or FALSE, a number, or a text, a date as
    its ISO text."""
    if value is None:
        return exp.Null()
    if isinstance(value, bool):
        return exp.Boolean(this=value)
    if isinstance(value, (int, float)):
        return exp.Literal.number(value_text(value))
    if isinstance(value, datetime.datetime):
        return exp.Literal.string(value.date().isoformat())
    return exp.Literal.string(str(value))


def value_text(value: object) -> str:
    """A value as the map and the Hive write it: a whole number with no `.0`."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return str(value)


def free_alias(name: str, taken: set[str]) -> str:
    """A short alias for a table that `taken` doesn't hold: the first letter of its name's last
    word, as file 15's W1 writes `job_runs r`, else of its first, else that letter and a
    number."""
    words = re.findall(r"[a-z]+", name.lower()) or ["t"]
    for letter in (words[-1][0], words[0][0]):
        if letter not in taken:
            return letter
    number = 2
    while f"{words[-1][0]}{number}" in taken:
        number += 1
    return f"{words[-1][0]}{number}"


# --- What a column holds, by the step that makes it -----------------------------------------


# What a column of a Table or of a query's rows holds, as `ColumnKind.holds` names it.
NUMBERS = "number"
TEXTS = "text"
DATES = "date"  # a date, or its ISO text, as 2026-09-24
TEXT_DATES = "text date"  # 8 digits of text, as 20260911 (file 11's M3)
TRUTHS = "truth"
NOTHING = ""  # no value to tell by


@dataclass(frozen=True)
class ColumnKind:
    """What a column holds, NUMBERS, TEXTS, DATES, TEXT_DATES, TRUTHS or NOTHING, a "" in it
    left out, as "" beside a date or a number is a blank, not text (Toolbox 9, ticket 62); and
    what a row of it may be:

    - `blank`, NULL; `empty`, ""; or `zero`, 0, which a division by it makes NULL;
    - `spaced`, a text with two spaces together inside it, which Excel's TRIM joins and Hive's
      doesn't (F5); `edge`, how many spaces, up to 2, one starts or ends with, which joining
      it to another may put together;
    - `as_text`, whether its numbers are text to Hive, as a column holding "" beside them is;
    - `outside`, whether it reads a table outside the workbook, whose cells no step goes back
      to (file 12's M1); and `loaded`, whether it reads a Table a query loads, whose cells are
      Excel's last load.

    A source Table's are read from its cells (`cells_kind`), and any other column's from the
    Hive of the step that makes it (`hive_kind`), back to those cells: what stands in the Table
    a query loads, SQL Builder's rows or an old load, never changes the Hive (Toolbox 9,
    ticket 60)."""

    holds: str = NOTHING
    blank: bool = True
    empty: bool = False
    zero: bool = True
    spaced: bool = False
    edge: int = 0
    as_text: bool = False
    outside: bool = False
    loaded: bool = False


# What a condition may rule out of a part of the Hive, as ColumnKind's fields name it.
BLANK = "blank"
EMPTY = "empty"
ZERO = "zero"
# Each part of the Hive a condition says something of, and what it can't be there.
RuledOut = frozenset[tuple[exp.Expression, str]]
NOTHING_RULED_OUT: RuledOut = frozenset()
# sqlglot's names for Hive's functions, by what each gives, whatever it reads; and those it
# reads as no function of its own, by their Hive names.
_GIVES_NUMBER = (exp.Neg, exp.Add, exp.Sub, exp.Mul, exp.Div, exp.Round, exp.Abs, exp.Pow,
                 exp.Sqrt, exp.Floor, exp.Ceil, exp.Length, exp.StrPosition, exp.Year,
                 exp.Month, exp.Day, exp.Quarter, exp.DateDiff, exp.MonthsBetween,
                 exp.DayOfWeek, exp.Sum, exp.Avg, exp.Count, exp.StddevSamp, exp.Variance,
                 exp.RowNumber)
_NUMBERS_BY_NAME = ("BROUND", "PMOD", "VAR_SAMP", "RANK")
_GIVES_TEXT = (exp.Concat, exp.ConcatWs, exp.Substring, exp.Upper, exp.Lower, exp.Initcap,
               exp.Trim, exp.Replace, exp.RegexpReplace, exp.Reverse, exp.TimeToStr)
_GIVES_DATE = (exp.TsOrDsAdd, exp.TsOrDsToDate, exp.LastDay, exp.AddMonths, exp.NextDay,
               exp.CurrentDate, exp.TimestampTrunc)
_GIVES_TRUTH = (exp.EQ, exp.NEQ, exp.LT, exp.GT, exp.LTE, exp.GTE, exp.And, exp.Or, exp.Not,
                exp.Is, exp.In, exp.Like, exp.Boolean)
# One reading a text as it is, where the others that give a number or a date read "" as NULL.
_READS_TEXT = (exp.Length, exp.StrPosition)
# A function giving NULL where nothing it reads is: a square root of a number below 0, and a
# spread of one value. A division is one only where it can be by 0.
_NULL_OF_NO_BLANK = (exp.Sqrt, exp.StddevSamp, exp.Variance)
# One that gives a value whatever it reads.
_NEVER_NULL = (exp.Count, exp.RowNumber, exp.Is)


def cells_kind(column: Column) -> ColumnKind:
    """What a column holds by its cells, a typed column's values or Excel's results."""
    values = [cell for cell in column.cells if cell is not None]
    holds = _values_hold([value for value in values if value != ""])
    texts = [value for value in values if isinstance(value, str)]
    return ColumnKind(
        holds, None in column.cells, empty="" in texts,
        zero=any(value == 0 and not isinstance(value, bool) for value in values),
        spaced=any("  " in text.strip(" ") for text in texts),
        edge=max((_spaces_at_an_edge(text) for text in texts), default=0),
        as_text=holds == NUMBERS and "" in texts)


def _spaces_at_an_edge(text: str) -> int:
    """How many spaces a text starts or ends with, the more of the two, up to 2."""
    return min(2, max(len(text) - len(text.lstrip(" ")), len(text) - len(text.rstrip(" "))))


def _values_hold(values: list[object]) -> str:
    if not values:
        return NOTHING
    if all(isinstance(value, bool) for value in values):
        return TRUTHS
    if all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values):
        return NUMBERS
    if all(isinstance(value, str) and TEXT_DATE.fullmatch(value) for value in values):
        return TEXT_DATES
    if all(_is_date_value(value) for value in values):
        return DATES
    return TEXTS


def hive_kind(expression: exp.Expression, column_kind: Callable[[exp.Column], ColumnKind],
              ruled_out: RuledOut = NOTHING_RULED_OUT) -> ColumnKind:
    """What an expression of Hive gives, from what each column it reads holds, `column_kind`'s;
    `ruled_out` is what the WHERE that keeps its row, or the IF it stands in, says a part of it
    can't be (`ruled_out_by`)."""
    kind = _kind_by_its_parts(expression, column_kind, ruled_out)
    return replace(kind, blank=kind.blank and (expression, BLANK) not in ruled_out,
                   empty=kind.empty and (expression, EMPTY) not in ruled_out,
                   zero=kind.zero and (expression, ZERO) not in ruled_out)


def _kind_by_its_parts(expression: exp.Expression,
                       column_kind: Callable[[exp.Column], ColumnKind],
                       ruled_out: RuledOut) -> ColumnKind:
    """What an expression gives, by its own kind: a column, a constant, a choice, a function."""
    if isinstance(expression, (exp.Column, exp.Null, exp.Literal)):
        return _leaf_kind(expression, column_kind)
    if isinstance(expression, (exp.Window, exp.Paren)):
        return hive_kind(expression.this, column_kind, ruled_out)
    if isinstance(expression, (exp.Case, exp.If)):
        return _choice_kind(expression, column_kind, ruled_out)
    read = [hive_kind(part, column_kind, ruled_out) for part in expression.iter_expressions()
            if not isinstance(part, (exp.DataType, exp.Var))]
    if isinstance(expression, exp.Coalesce):
        return _coalesce_kind(read)
    if isinstance(expression, exp.Cast):
        return _cast_kind(expression, read[0])
    return _function_kind(expression, read)


def _leaf_kind(leaf: exp.Column | exp.Null | exp.Literal,
               column_kind: Callable[[exp.Column], ColumnKind]) -> ColumnKind:
    """What a column, NULL, a text or a number is."""
    if isinstance(leaf, exp.Column):
        return column_kind(leaf)
    if isinstance(leaf, exp.Null):
        return ColumnKind(zero=False)
    return cells_kind(Column("", TYPED, [leaf.this if leaf.is_string else float(leaf.this)]))


def _choice_kind(choice: exp.Case | exp.If, column_kind: Callable[[exp.Column], ColumnKind],
                 ruled_out: RuledOut) -> ColumnKind:
    """What a CASE or an IF gives: what any of its values is, NULL where none is chosen, each
    read where its condition holds and none before it does."""
    whens = [choice]
    otherwise = choice.args.get("false")
    if isinstance(choice, exp.Case):
        whens, otherwise = choice.args["ifs"], choice.args.get("default")
    kinds = []
    for when in whens:
        value = when.args["true"]
        if choice.this is not None and isinstance(choice, exp.Case):
            # CASE x WHEN 'a': what stands after WHEN is a value, no condition.
            kinds.append(hive_kind(value, column_kind, ruled_out))
            continue
        kinds.append(hive_kind(value, column_kind, ruled_out | ruled_out_by(when.this)))
        ruled_out = ruled_out | ruled_out_by(when.this, holds=False)
    return either_kind([*kinds, hive_kind(otherwise or exp.Null(), column_kind, ruled_out)])


def _coalesce_kind(read: list[ColumnKind]) -> ColumnKind:
    """What a COALESCE gives: any value up to the first that is never blank, as none after it
    is ever read."""
    reached = []
    for kind in read:
        reached.append(kind)
        if not kind.blank:
            break
    return replace(either_kind(reached), blank=all(kind.blank for kind in reached))


def _cast_kind(cast: exp.Cast, read: ColumnKind) -> ColumnKind:
    """What a CAST gives: a number, "" read as NULL; or text, a date made text still a date."""
    if not cast.to.is_type(*exp.DataType.TEXT_TYPES):
        return ColumnKind(NUMBERS, read.blank or read.empty, zero=read.zero,
                          outside=read.outside, loaded=read.loaded)
    if read.holds == DATES:
        return read
    return replace(read, holds=TEXTS, as_text=False)


def either_kind(kinds: list[ColumnKind]) -> ColumnKind:
    """What a column holds whose rows are from any of several: TEXTS where they differ, a
    blank, NULL or "", aside; and what a row of any of them may be."""
    found = {kind.holds for kind in kinds} - {NOTHING}
    if not found:
        holds = NOTHING
    elif found == {DATES, TEXT_DATES}:
        holds = DATES
    elif len(found) > 1:
        holds = TEXTS
    else:
        (holds,) = found
    empty = any(kind.empty for kind in kinds)
    return ColumnKind(
        holds, any(kind.blank for kind in kinds), empty, any(kind.zero for kind in kinds),
        any(kind.spaced for kind in kinds), max((kind.edge for kind in kinds), default=0),
        as_text=holds == NUMBERS and (empty or any(kind.as_text for kind in kinds)),
        outside=any(kind.outside for kind in kinds), loaded=any(kind.loaded for kind in kinds))


def _function_kind(expression: exp.Expression, read: list[ColumnKind]) -> ColumnKind:
    """What a function or an operator gives, from what it reads."""
    kind = either_kind(read)
    holds = _function_gives(expression)
    blank = kind.blank or isinstance(expression, _NULL_OF_NO_BLANK)
    if isinstance(expression, exp.Div):
        blank = blank or read[1].zero
    if isinstance(expression, _NEVER_NULL):
        blank = False
    if holds is None:
        if isinstance(expression, exp.Greatest):
            # "" is below every other text.
            return replace(kind, blank=blank, empty=all(each.empty for each in read))
        return replace(kind, blank=blank)
    if holds == TEXTS:
        return _text_kind(expression, read, replace(kind, holds=TEXTS, blank=blank,
                                                    as_text=False))
    if holds in (NUMBERS, DATES) and not isinstance(expression, (*_READS_TEXT, *_NEVER_NULL)):
        blank = blank or kind.empty
    return ColumnKind(holds, blank, zero=_can_be_zero(expression, read),
                      outside=kind.outside, loaded=kind.loaded)


def _can_be_zero(expression: exp.Expression, read: list[ColumnKind]) -> bool:
    """Whether a function's number can be 0."""
    if isinstance(expression, exp.RowNumber):
        return False
    if isinstance(expression, (exp.Neg, exp.Abs, exp.Div)):
        return read[0].zero
    if isinstance(expression, exp.Mul):
        return any(kind.zero for kind in read)
    return True


def _function_gives(expression: exp.Expression) -> str | None:
    """What a function or an operator gives, by its name; None for one giving what it reads,
    as MAX and LEAST do."""
    name = ""
    if isinstance(expression, exp.Anonymous):
        name = expression.name.upper()
    elif isinstance(expression, exp.Func):
        name = expression.sql_name()
    if name in _NUMBERS_BY_NAME:
        return NUMBERS
    for holds, functions in ((NUMBERS, _GIVES_NUMBER), (TEXTS, _GIVES_TEXT),
                             (DATES, _GIVES_DATE), (TRUTHS, _GIVES_TRUTH)):
        if isinstance(expression, functions):
            return holds
    return None


def _text_kind(expression: exp.Expression, read: list[ColumnKind],
               kind: ColumnKind) -> ColumnKind:
    """What a function giving text gives: `kind`, what it reads, but for the spaces it can put
    together, and whether it can be ""."""
    # A part of a text may start or end at a space inside it.
    given = replace(kind, empty=True, edge=max(kind.edge, 1))
    if isinstance(expression, exp.Concat):
        given = replace(kind, empty=all(each.empty for each in read),
                        spaced=_joins_spaces(read))
    elif isinstance(expression, exp.ConcatWs):
        separated = [read[1]]
        for each in read[2:]:
            separated += [read[0], each]
        given = replace(kind, spaced=_joins_spaces(separated))
    elif isinstance(expression, (exp.Upper, exp.Lower, exp.Initcap)):
        given = kind
    elif isinstance(expression, exp.Trim):
        given = replace(kind, empty=True, edge=0)
    elif isinstance(expression, exp.TimeToStr):
        given = replace(kind, empty=False, spaced=False, edge=0)
    elif isinstance(expression, exp.Replace):
        new = expression.args.get("replacement")
        given = replace(kind, empty=True, edge=2,
                        spaced=read[0].spaced or not _keeps_spaces_apart(new))
    elif isinstance(expression, exp.RegexpReplace) and expression.expression.name == " +":
        given = replace(kind, spaced=False, edge=1)
    return given


def _keeps_spaces_apart(new: exp.Expression | None) -> bool:
    """Whether a text put in place of another can't put two spaces together: one written out,
    with no space at either end, that is no empty text."""
    return (isinstance(new, exp.Literal) and new.this != "" and "  " not in new.this
            and _spaces_at_an_edge(new.this) == 0)


def _joins_spaces(parts: list[ColumnKind]) -> bool:
    """Whether texts joined in order may hold two spaces together: one of them does, or one
    ends with a space and the next that isn't "" starts with one."""
    after_a_space = False
    for part in parts:
        if part.spaced or part.edge > 1 or (part.edge and after_a_space):
            return True
        after_a_space = bool(part.edge) or (after_a_space and part.empty)
    return False


def value_with_empty_text_as_null(value: exp.Expression, kind: ColumnKind) -> exp.Expression:
    """A column as COUNT, MIN and MAX must read it where it may hold "", which Excel leaves
    out: numbers that are text to Hive made numbers, "" NULL; and a "" beside dates NULL."""
    if kind.as_text:
        return rule_hive("CAST(p0 AS DOUBLE)", p0=value)
    if kind.empty and kind.holds in (DATES, NOTHING):
        return rule_hive("IF(p0 = '', NULL, p0)", p0=value)
    return value


# --- What a condition rules out --------------------------------------------------------------


def ruled_out_by(condition: exp.Expression, holds: bool = True) -> RuledOut:
    """What a part of the Hive can't be where a condition holds, or with `holds` False, where
    it is false or NULL, as where an IF takes its other value: `n > 0` rules out a blank and 0
    of n, and `n IS NULL`, where it doesn't hold, a blank."""
    found = NOTHING_RULED_OUT
    if isinstance(condition, exp.Paren):
        found = ruled_out_by(condition.this, holds)
    elif isinstance(condition, (exp.And, exp.Or)):
        left = ruled_out_by(condition.this, holds)
        right = ruled_out_by(condition.expression, holds)
        # Both sides of an AND that holds do, and neither of an OR that doesn't.
        found = left & right
        if isinstance(condition, exp.And) == holds:
            found = left | right
    elif isinstance(condition, exp.Not) and isinstance(condition.this, exp.Is):
        # IS NULL is never NULL itself, so NOT of it holds just where it doesn't.
        found = ruled_out_by(condition.this, not holds)
    elif isinstance(condition, exp.Is) and isinstance(condition.expression, exp.Null):
        found = _ruled_out_of_part(condition.this, [EMPTY, ZERO] if holds else [BLANK])
    elif isinstance(condition, (exp.In, exp.Like)) and holds:
        found = _ruled_out_of_part(condition.this, [BLANK])
    elif type(condition) in _COMPARED:
        found = _ruled_out_by_comparing(condition, holds)
    return found


# Each comparison as Python makes it.
_COMPARED: dict[type[exp.Expression], Callable[[object, object], bool]] = {
    exp.EQ: eq, exp.NEQ: ne, exp.LT: lt, exp.GT: gt, exp.LTE: le, exp.GTE: ge}


def _ruled_out_by_comparing(condition: exp.Expression, holds: bool) -> RuledOut:
    """What a comparison rules out: where it holds, a blank on either side, as one with NULL
    never does; and "" and 0 beside a constant, where it would come out the other way."""
    found = NOTHING_RULED_OUT
    sides = (condition.this, condition.expression)
    for place, side in enumerate(sides):
        if holds:
            found |= _ruled_out_of_part(side, [BLANK])
        other = _constant_value(sides[1 - place])
        if other is None:
            continue
        for what, value in ((EMPTY, ""), (ZERO, 0)):
            if what == ZERO and isinstance(other, str):
                continue
            pair = (value, other) if place == 0 else (other, value)
            # Hive compares "" with a number as NULL, which doesn't hold.
            would_hold = type(other) is not float or value != ""
            would_hold = would_hold and _COMPARED[type(condition)](*pair)
            if would_hold != holds:
                found |= _ruled_out_of_part(side, [what])
    return found


def _constant_value(part: exp.Expression) -> str | float | None:
    """The text or the number a part writes out, or None where it is neither."""
    if isinstance(part, exp.Neg) and isinstance(part.this, exp.Literal) and part.this.is_number:
        return -float(part.this.this)
    if not isinstance(part, exp.Literal):
        return None
    return part.this if part.is_string else float(part.this)


def _ruled_out_of_part(part: exp.Expression, ruled_out: list[str]) -> RuledOut:
    """What is ruled out of a part, and so of the column in it, where it is COALESCE(c, 0),
    COALESCE(c, '') or CAST(c AS STRING): a COALESCE that isn't 0 is of no 0 and no blank."""
    found = frozenset((part, what) for what in ruled_out)
    if isinstance(part, exp.Paren):
        return found | _ruled_out_of_part(part.this, ruled_out)
    if isinstance(part, exp.Cast) and part.to.is_type(*exp.DataType.TEXT_TYPES):
        inner = [what for what in ruled_out if what != ZERO]
        return found | _ruled_out_of_part(part.this, inner)
    if isinstance(part, exp.Coalesce) and len(part.expressions) == 1:
        inner = [what for what in ruled_out if what != BLANK]
        filled = _constant_value(part.expressions[0])
        if (EMPTY in ruled_out and filled == "") or (ZERO in ruled_out and filled == 0):
            inner.append(BLANK)
        return found | _ruled_out_of_part(part.this, inner)
    return found


def is_empty_table(table: Table) -> bool:
    """Whether a Table holds no row: Excel keeps one blank row in a Table with none."""
    typed = [column for column in table.columns if column.kind == TYPED]
    if table.loaded_by or not typed:
        return False
    return all(column.cells == [None] for column in typed)


def tables_sql_builder_worked_out(workbook: Workbook) -> set[str]:
    """Each Table whose rows SQL Builder worked out, by its name in lower case."""
    names = set()
    for sheet in workbook.sheets:
        for value in sheet.cells.values():
            if isinstance(value, str) and value.startswith(WORKED_OUT_LABEL):
                names.add(value.removeprefix(WORKED_OUT_LABEL).lower())
    return names


def steps_kind(header: str, table: Table, book: Book) -> ColumnKind | None:
    """What a column of a Table a query loads holds, by the query's steps. None where no step
    makes it, or where it goes back to a table outside the workbook: Excel's last load, the
    cells in the Table, is then all there is to say (file 12's M1)."""
    kinds = book.kinds.get(Piece(POWER_QUERY, table.loaded_by), {})
    kind = _kind_named(hive_name(header), kinds)
    if kind is None or kind.outside:
        return None
    return kind


def _kind_named(name: str, kinds: dict[str, ColumnKind]) -> ColumnKind | None:
    """What the column `name` of `kinds` holds, whatever its case, as Excel matches a header,
    or None where there is none."""
    for each, kind in kinds.items():
        if each.lower() == name.lower():
            return kind
    return None


def table_kinds(table: Table, book: Book) -> dict[str, ColumnKind]:
    """What each column of a Table holds, by its name in the Hive: from the step that makes it
    where one does (`steps_kind`), else a typed column's from its cells, an empty Table's with
    no blank; a formula column's once `table_query` has written it."""
    piece = Piece(EXCEL_TABLE, table.name)
    if piece in book.kinds:
        return book.kinds[piece]
    from_query = book.kinds.get(Piece(POWER_QUERY, table.loaded_by), {})
    kinds = {}
    for column in table.columns:
        name = hive_name(column.header)
        kind = steps_kind(column.header, table, book)
        if kind is not None:
            kinds[name] = kind
        elif column.kind == TYPED:
            # A column the query gives, but no step's, is one of a table outside the workbook.
            kinds[name] = replace(cells_kind(column),
                                  outside=_kind_named(name, from_query) is not None)
            if is_empty_table(table):
                kinds[name] = ColumnKind(blank=False)
    book.kinds[piece] = kinds
    return kinds


def kind_of_column(column: exp.Column, query: TableQuery) -> ColumnKind:
    """What a column a Table's SELECT reads holds: its own Table's as `table_kinds` gives it, a
    joined one's too, but blank where its LEFT JOIN finds no row."""
    if column.table == query.alias:
        return table_kinds(query.table, query.book).get(column.name, ColumnKind())
    for join in query.joins:
        if join.alias != column.table:
            continue
        if isinstance(join, Lookup):
            kind = table_kinds(join.table, query.book).get(column.name, ColumnKind())
            return replace(kind, blank=True)
        return ColumnKind(NUMBERS)
    return ColumnKind()


def kind_in(expression: exp.Expression, place: Place) -> ColumnKind:
    """What a part of a formula gives, as its Table's SELECT reads it."""
    return hive_kind(expression, functools.partial(kind_of_column, query=place.query))


# --- Hive from a rule's text ----------------------------------------------------------------


@functools.cache
def _rule_tree(text: str) -> exp.Expression:
    return read_hive(f"SELECT {text}")[0].expressions[0]


def rule_hive(text: str, **parts: exp.Expression) -> exp.Expression:
    """The Hive of a rule as file 11 writes it, such as `SUBSTR(p0, 1, p1)`, each placeholder
    column in it, p0, p1 and so on, replaced by its part, bracketed where an operator holds
    it. sqlglot reads the rule's text, so the tree is the one it reads the same Hive into."""
    def put(node: exp.Expression) -> exp.Expression:
        if isinstance(node, exp.Column) and not node.table and node.name in parts:
            part = parts[node.name].copy()
            if isinstance(node.parent, (exp.Binary, exp.Not, exp.Neg)):
                return operand_hive(part, type(node.parent))
            return part
        return node
    return _rule_tree(text).transform(put)


def hive_call(name: str, args: list[exp.Expression]) -> exp.Expression:
    """Hive's function `name` called on `args`, as sqlglot reads `NAME(a, b)`."""
    places = ", ".join(f"p{number}" for number in range(len(args)))
    parts = {f"p{number}": arg for number, arg in enumerate(args)}
    return rule_hive(f"{name}({places})", **parts)


def operand_hive(side: exp.Expression, holder: type[exp.Expression],
              right: bool = False) -> exp.Expression:
    """`side` as an operator `holder` holds it: in brackets where it holds its own sides less
    tightly, or as tightly on the right but for `+`, `*`, AND and OR, which may chain."""
    inner = PRECEDENCE.get(type(side))
    outer = PRECEDENCE.get(holder)
    if inner is None or outer is None:
        return side
    chains = type(side) is holder and holder in (exp.Add, exp.Mul, exp.And, exp.Or)
    if inner < outer or (right and inner == outer and not chains):
        return exp.Paren(this=side)
    return side


def binary(kind: type[exp.Expression], left: exp.Expression,
           right: exp.Expression) -> exp.Expression:
    """Two sides joined by Hive's operator `kind`, each bracketed where it must be."""
    return kind(this=operand_hive(left, kind), expression=operand_hive(right, kind, right=True))


def all_of(conditions: list[exp.Expression]) -> exp.Expression:
    """Conditions joined with AND (file 11's F2, I2)."""
    joined = conditions[0]
    for condition in conditions[1:]:
        joined = binary(exp.And, joined, condition)
    return joined


# --- A Table's SELECT -----------------------------------------------------------------------


def table_query(table: Table, base: exp.Expression, book: Book) -> exp.Select:
    """A Table's SELECT, its columns in the Table's order: each typed column read from `base`,
    what the Table reads (`<database>.<table>`, a step's CTE, or a query's or a summary's
    rows), each formula column by file 11's rule or `NULL AS` its header, and each join its
    formulas need. What its map names goes into the Book's notes."""
    query = _formulas_written(table, base, book)
    first = _windows_read_first(query)
    while first:
        query = _reading_windows_first(query, first)
        first = _windows_read_first(query)
    columns = [_select_column(column, query) for column in table.columns]
    select = _select_of(columns, query)
    book.notes += query.notes
    for column in table.columns:
        if column.kind != TYPED:
            table_kinds(table, book)[hive_name(column.header)] = _formula_kind(column, query)
    return select


def _formulas_written(table: Table, base: exp.Expression, book: Book,
                      made: tuple[str, ...] = ()) -> TableQuery:
    """A Table's SELECT with each formula column written, but those `base` has already `made`,
    each read by its name."""
    alias = free_alias(table.name, set())
    query = TableQuery(table, book, alias, {alias}, base, made=made)
    query.written = {header: column_hive(header, alias) for header in made}
    for column in table.columns:
        if column.kind != TYPED and column.header not in query.written:
            write_formula_column(column, query)
    return query


def _select_of(columns: list[exp.Expression], query: TableQuery) -> exp.Select:
    """The SELECT of `columns`, with each join they read."""
    _drop_unread_joins(query, columns)
    select = exp.select(*columns).from_(_aliased(query.base, query.alias))
    for join in query.joins:
        select = select.join(_join_hive(join, query))
    if not query.joins and isinstance(query.base, exp.Table):
        select = _without_alias(select, query.alias)
    return select


def _windows_read_first(query: TableQuery) -> list[Column]:
    """The formula columns whose window must be worked out before the rest: another column's
    window reads it, as a rank of a running total does, or a join's key. Hive takes no window
    inside a window, or in ON (I6)."""
    read = _parts_with_no_window(query)
    first = []
    for column in query.table.columns:
        expression = query.written.get(column.header)
        if expression is None or not expression.find(exp.Window):
            continue
        reads_a_window = any(window.find_ancestor(exp.Window)
                             for window in expression.find_all(exp.Window))
        if not reads_a_window and any(expression in part.walk() for part in read):
            first.append(column)
    return first


def _parts_with_no_window(query: TableQuery) -> list[exp.Expression]:
    """Each part of the SELECT that Hive takes no window in: what a window reads, and what a
    join matches on."""
    parts: list[exp.Expression] = []
    for expression in query.written.values():
        windows = expression.find_all(exp.Window) if expression is not None else []
        for window in windows:
            parts += window.iter_expressions()
    for join in query.joins:
        if isinstance(join, Lookup):
            parts.append(join.key)
        elif isinstance(join, (Totals, PivotJoin)):
            parts += [value for _, value in join.keys]
    return parts


def _reading_windows_first(query: TableQuery, first: list[Column]) -> TableQuery:
    """The Table's SELECT written again, over rows that hold the columns of `first`, and those
    made before them, already worked out."""
    table, book = query.table, query.book
    made = [column for column in table.columns
            if column in first or column.header in query.made]
    for column in first:
        table_kinds(table, book)[hive_name(column.header)] = _formula_kind(column, query)
    typed = [column for column in table.columns if column.kind == TYPED]
    base = _select_of([_select_column(column, query) for column in [*typed, *made]], query)
    again = _formulas_written(table, base, book, tuple(column.header for column in made))
    places = {f"{table.name}[{column.header}]" for column in made}
    again.notes = [note for note in query.notes if note.where in places] + again.notes
    return again


def _formula_kind(column: Column, query: TableQuery) -> ColumnKind:
    """What a formula column holds, by its Hive; a date where its formula is one Excel shows
    as a date, whatever text the Hive makes it of."""
    expression = query.written[column.header]
    if expression is None:
        return ColumnKind()
    kind = hive_kind(expression, functools.partial(kind_of_column, query=query))
    if is_date(ThisRow("", column.header), Place(query, column.header, [])):
        return replace(kind, holds=DATES)
    return kind


def _select_column(column: Column, query: TableQuery) -> exp.Expression:
    if column.kind == TYPED:
        return column_hive(column.header, query.alias)
    expression = query.written[column.header]
    if expression is None:
        expression = exp.Null()
    if isinstance(expression, exp.Column) and expression.name == hive_name(column.header):
        return expression
    return exp.alias_(expression, identifier(column.header))


def _aliased(base: exp.Expression, alias: str) -> exp.Expression:
    """What a SELECT reads, as its FROM writes it, after its alias."""
    if isinstance(base, exp.Table):
        held = base.copy()
        held.set("alias", exp.TableAlias(this=exp.Identifier(this=alias)))
        return held
    return exp.Subquery(this=base.copy(), alias=exp.TableAlias(this=exp.Identifier(this=alias)))


def _without_alias(select: exp.Select, alias: str) -> exp.Select:
    """A SELECT that joins nothing, written without its FROM's alias, as file 11's W1 is."""
    def plain(node: exp.Expression) -> exp.Expression:
        if isinstance(node, exp.Column) and node.table == alias:
            return exp.Column(this=node.this.copy())
        return node
    select = select.transform(plain)
    select.find(exp.From).this.set("alias", None)
    return select


def _join_hive(join: Lookup | Totals | RowTotals | PivotJoin, query: TableQuery) -> exp.Join:
    """A join a formula needs: a lookup's LEFT JOIN on its key (F8), a LEFT JOIN of a Table's
    totals on its groups, or a CROSS JOIN of totals with no group (F9, I3), a LEFT JOIN of
    each row's totals on its key columns (I1), or a LEFT JOIN of a pivot's rows on the fields
    a GETPIVOTDATA names, a CROSS JOIN where it names none (PG1)."""
    if isinstance(join, PivotJoin):
        if not join.keys:
            return exp.Join(this=_aliased(join.pivot_rows, join.alias), kind="CROSS")
        on = all_of([binary(exp.EQ, value, column_hive(name, join.alias))
                     for name, value in join.keys])
        return exp.Join(this=_aliased(join.pivot_rows, join.alias), side="LEFT", on=on)
    if isinstance(join, RowTotals):
        on = all_of([binary(exp.EQ, column_hive(key, query.alias), column_hive(key, join.alias))
                     for key in join.keys])
        return exp.Join(this=_aliased(join.totals, join.alias), side="LEFT", on=on)
    read = query.book.reads[Piece(EXCEL_TABLE, join.table.name)]
    if isinstance(join, Lookup):
        on = binary(exp.EQ, join.key, column_hive(join.column, join.alias))
        return exp.Join(this=_aliased(read, join.alias), side="LEFT", on=on)
    groups = [column_hive(name) for name, _ in join.keys]
    source = read.copy()
    if not isinstance(read, exp.Table):
        source = _aliased(read, join.table.name[0].lower())
    totals = exp.select(*groups, *join.totals).from_(source)
    if join.where is not None:
        totals = totals.where(join.where)
    if not groups:
        return exp.Join(this=_aliased(totals, join.alias), kind="CROSS")
    totals = totals.group_by(*[group.copy() for group in groups])
    on = all_of([binary(exp.EQ, value, column_hive(name, join.alias))
                 for name, value in join.keys])
    return exp.Join(this=_aliased(totals, join.alias), side="LEFT", on=on)


def _drop_unread_joins(query: TableQuery, columns: list[exp.Expression]) -> None:
    """Leave out each join no column reads, such as one a refused formula added, and each
    total no column reads; a lookup whose key reads another join keeps that one."""
    read = _join_aliases_read(columns)
    kept: list[Lookup | Totals | RowTotals | PivotJoin] = []
    for join in reversed(query.joins):
        if join.alias not in read:
            continue
        kept.insert(0, join)
        if isinstance(join, Lookup):
            read |= _join_aliases_read([join.key])
        elif isinstance(join, (Totals, PivotJoin)):
            read |= _join_aliases_read([value for _, value in join.keys])
        if isinstance(join, Totals):
            names = _columns_read(columns, join.alias)
            join.totals = [total for total in join.totals if total.alias in names]
    query.joins = kept


def _join_aliases_read(expressions: list[exp.Expression]) -> set[str]:
    found = set()
    for expression in expressions:
        found |= {column.table for column in expression.find_all(exp.Column) if column.table}
    return found


def _columns_read(expressions: list[exp.Expression], alias: str) -> set[str]:
    found = set()
    for expression in expressions:
        found |= {column.name for column in expression.find_all(exp.Column)
                  if column.table == alias}
    return found


# --- A formula column -----------------------------------------------------------------------


def write_formula_column(column: Column, query: TableQuery) -> None:
    """Write one formula column's Hive into `query.written`: its formula by its rule, each
    value typed over it in a CASE (V1, V2); or, refused, None, named with why (X1)."""
    query.writing.append(column.header)
    place = Place(query, column.header, [])
    where = f"{query.table.name}[{column.header}]"
    try:
        expression = _formula_column_hive(column, place)
    except Refused as refusal:
        query.written[column.header] = None
        query.notes.append(Note(REFUSED, refusal.rule, where, f"NULL in its place: "
                                f"{refusal.why}", refusal.why, refusal.slip))
        return
    finally:
        query.writing.pop()
    query.written[column.header] = expression
    query.notes += list(dict.fromkeys(place.marks))


def _formula_column_hive(column: Column, place: Place) -> exp.Expression:
    formulas = [cell for cell in column.cells if is_formula(cell)]
    if any(formula != formulas[0] for formula in formulas):
        raise Refused("X1", "its rows hold different formulas")
    part = read_formula(formulas[0])
    check_named_refusals(part, place)
    expression = hive_of(part, place)
    typed = [(row, cell) for row, cell in enumerate(column.cells) if not is_formula(cell)]
    if typed:
        expression = typed_over_hive(column, typed, expression, place)
    return expression


def check_named_refusals(part: FormulaPart, place: Place) -> None:
    """Refuse a formula holding anything file 11's X1 refuses by name, before the rest of it
    is read: the first such part it writes names it. A GETPIVOTDATA's cell of its pivot only
    says which pivot it reads, so it isn't refused (`workbooks/pivot_hive.py`, PG1)."""
    names = place.query.book.workbook.defined_names
    calls = [each for each in parts_of(part) if isinstance(each, Call)]
    # Each GETPIVOTDATA's own cell of its pivot, by the part it is in the tree (id), so the same
    # address anywhere else in the formula is still refused.
    pivot_cells = {id(call.args[1]) for call in calls
                   if call.name == "GETPIVOTDATA" and len(call.args) > 1}
    for each in parts_of(part):
        if isinstance(each, Call) and each.name in NAMED_REFUSALS:
            raise Refused("X1", NAMED_REFUSALS[each.name])
        if isinstance(each, Call) and _defined_name(each.name, names) is not None:
            raise Refused("X1", f"{each.name} is a defined name holding a formula, "
                                f"{_defined_name(each.name, names)}")
        if isinstance(each, CellAddress) and id(each) not in pivot_cells:
            raise Refused("X1", f"it reads {each.text.replace('$', '')}, a cell outside a "
                                "Table, by its address")
        if isinstance(each, ThisRow) and is_own(each.table, place) and (
                each.column.lower() == place.column.lower()):
            raise Refused("X1", "circular: it reads its own column")


def _defined_name(name: str, names: dict[str, str]) -> str | None:
    for defined, refers_to in names.items():
        if defined.lower() == name.lower():
            return refers_to
    return None


def row_cell_hive(header: str, place: Place) -> exp.Expression:
    """A column of the row as a formula reads it (M1): as `this_row` gives it, but a typed
    column with a blank in the workbook, or one a query's steps can leave blank, is
    COALESCE(x, 0), COALESCE(x, FALSE) for a column of TRUE and FALSE, or COALESCE(x, '') for
    one of text or dates, as Excel reads a blank, marked "blank"; inside an -IF(S) form or
    ISBLANK, which skip a blank as SUM and AVG skip NULL, as it is."""
    expression = this_row(header, place)
    column = column_named(place.query.table, header)
    if place.blank_as_is or column.kind != TYPED:
        return expression
    kind = typed_column_kind(column, place)
    if not kind.blank:
        return expression
    blank: exp.Expression = exp.Literal.string("")
    if kind.holds == TRUTHS:
        blank = exp.Boolean(this=False)
    elif kind.holds == NUMBERS or (kind.holds == NOTHING and not kind.empty):
        blank = exp.Literal.number("0")
    _mark_blank(column, hive_name(column.header), sql_text(blank), place)
    return hive_call("COALESCE", [expression, blank])


def _mark_blank(column: Column, value: str, blank: str, place: Place) -> None:
    """Mark a column that can be blank, read as `COALESCE(value, blank)` (M1)."""
    has_blank = "has a blank in the workbook"
    if steps_kind(column.header, place.query.table, place.query.book) is not None:
        has_blank = "can be blank in its query's rows"
    place.marks.append(Note(MARK, "M1", f"{place.query.table.name}[{place.column}]",
                            f"blank: {column.header} {has_blank}, which Excel "
                            f"reads as {blank} and Hive as NULL, so it is "
                            f"COALESCE({value}, {blank})"))


def text_operand_hive(part: FormulaPart, place: Place) -> exp.Expression:
    """A part of a formula that `&` or a text function reads: as its rule gives it, but this
    row's cell of a number or of TRUE and FALSE that can be blank, which is no text there, is
    `COALESCE(CAST(x AS STRING), '')` (M1)."""
    if is_typed_cell(part, place):
        cell = cell_as_it_is(part, place)
        kind = kind_in(cell, place)
        # A column of blanks alone is read as numbers, as row_cell_hive reads it.
        no_text = kind.holds in (NUMBERS, TRUTHS) or (kind.holds == NOTHING and not kind.empty)
        if no_text and kind.blank:
            column = column_named(place.query.table, part.column)
            _mark_blank(column, f"CAST({hive_name(column.header)} AS STRING)", "''", place)
            return rule_hive("COALESCE(CAST(p0 AS STRING), '')", p0=cell)
    return hive_of(part, place)


def typed_column_kind(column: Column, place: Place) -> ColumnKind:
    """What a typed column of the formula's own Table holds."""
    return table_kinds(place.query.table, place.query.book)[hive_name(column.header)]


def this_row(header: str, place: Place) -> exp.Expression:
    """A column of the formula's own row: a typed column as its Table reads it, a formula
    column as its own Hive, written in its place (file 11's I6: never a name AS made)."""
    table = place.query.table
    column = column_named(table, header)
    if column is None:
        raise Refused("X1", f"it reads [{header}], which {table.name} doesn't have",
                      Slip(table.name, header))
    if column.kind == TYPED:
        return column_hive(column.header, place.query.alias)
    query = place.query
    if column.header in query.writing:
        raise Refused("X1", f"circular: it reads {column.header}, which reads it")
    if column.header not in query.written:
        write_formula_column(column, query)
    expression = query.written[column.header]
    if expression is None:
        raise Refused("X1", f"it reads {column.header}, which is refused")
    return expression.copy()


def typed_over_hive(column: Column, typed: list[tuple[int, object]],
                    expression: exp.Expression, place: Place) -> exp.Expression:
    """A formula column with values typed over it: a CASE on each such row, matched on the
    columns its Keys row names (V1), or else on every typed column of the row, said (V2)."""
    table = place.query.table
    keys = key_columns(table, place)
    where = f"{table.name}[{column.header}]"
    if not keys:
        keys = [other for other in table.columns if other.kind == TYPED]
        place.marks.append(Note(MARK, "V2", where, "no Keys row names its Table, so each "
                                "typed-over value is matched on every typed column of its "
                                "row"))
    case = exp.Case()
    for row, value in typed:
        match = all_of([_key_match_condition(key, row, place) for key in keys])
        case = case.when(match, constant_hive(value))
        shown = in_words([f"{key.header} is {value_text(key.cells[row])}" for key in keys])
        place.query.notes.append(Note(TYPED_OVER, "V1", where,
                                      f"{value_text(value)} typed over its formula where "
                                      f"{shown}"))
    return case.else_(expression)


def key_columns(table: Table, place: Place) -> list[Column]:
    """The columns the Keys Table's row for `table` names, each one the Table has."""
    keys = tables_of(place.query.book.workbook).get(KEYS.lower())
    if keys is None or len(keys.columns) < 2:
        return []
    for name, columns in zip(keys.columns[0].cells, keys.columns[1].cells, strict=True):
        if str(name or "").lower() == table.name.lower():
            found = [column_named(table, key.strip()) for key in str(columns).split(",")]
            return [column for column in found if column is not None]
    return []


def _key_match_condition(key: Column, row: int, place: Place) -> exp.Expression:
    """Whether a row is row `row` of the workbook by its key column `key`'s value there."""
    value = key.cells[row]
    if value is None:
        return rule_hive("p0 IS NULL", p0=this_row(key.header, place))
    return binary(exp.EQ, this_row(key.header, place), constant_hive(value))


# --- Each part of a formula ----------------------------------------------------------------


def hive_of(part: FormulaPart, place: Place) -> exp.Expression:
    """A part of a formula as the Hive its rule in file 11 gives, or refused."""
    if isinstance(part, Constant):
        return constant_hive(part.value)
    if isinstance(part, ThisRow):
        if not is_own(part.table, place):
            raise Refused("X1", f"it reads one row of {part.table} by its place")
        return row_cell_hive(part.column, place)
    if isinstance(part, WholeColumn):
        return _whole_column_hive(part, place)
    if isinstance(part, Call):
        return _call_hive(part, place)
    if isinstance(part, Operation):
        return operation_hive(part, place)
    return _other_part_hive(part, place)


def _other_part_hive(part: FormulaPart, place: Place) -> exp.Expression:
    """A part with `-` before it or `%` after it, or a name; any other part is refused."""
    if isinstance(part, Negative):
        return exp.Neg(this=operand_hive(hive_of(part.operand, place), exp.Neg))
    if isinstance(part, Percent):
        return binary(exp.Div, hive_of(part.operand, place), exp.Literal.number("100"))
    if isinstance(part, Name):
        return _name_hive(part, place)
    raise Refused("X1", _unread_part(part))


def _unread_part(part: FormulaPart) -> str:
    if isinstance(part, WholeTable):
        return f"it reads the whole Table {part.table}, which spills an array"
    if isinstance(part, TablePart):
        return f"it reads {part.text}, a part of a Table by its place"
    if isinstance(part, AnyOf):
        return "it matches several values outside an -IFS form"
    return "an argument is left empty"


def _whole_column_hive(part: WholeColumn, place: Place) -> exp.Expression:
    """A whole column, inside SUMPRODUCT or an -IFS form's window, as one row's cell of it;
    anywhere else, a spilled array, refused."""
    if place.row_table and part.table.lower() == place.row_table.lower():
        if is_own(part.table, place):
            return this_row(part.column, place)
        table = table_named(part.table, place)
        if column_named(table, part.column) is None:
            raise Refused("X1", f"it reads {part.table}[{part.column}], which {part.table} "
                                "doesn't have", Slip(table.name, part.column))
        return column_hive(column_named(table, part.column).header)
    raise Refused("X1", f"it reads the whole column {part.table}[{part.column}], which "
                        "spills an array")


def _call_hive(call: Call, place: Place) -> exp.Expression:
    write = place.query.book.functions.get(call.name)
    if write is None:
        raise Refused("X1", f"{call.name} is a formula the Toolbox doesn't convert")
    return write(call, place)


def _name_hive(part: Name, place: Place) -> exp.Expression:
    """A defined name for a cell outside a Table: its value, written in, marked to move it to
    Parameters (M5). Any other name is refused."""
    book = place.query.book
    if part.name.lower() in tables_of(book.workbook):
        raise Refused("X1", f"it reads the whole Table {part.name}, which spills an array")
    refers_to = _defined_name(part.name, book.workbook.defined_names)
    if refers_to is None:
        raise Refused("X1", f"it reads {part.name}, which the workbook doesn't define",
                      Slip("", part.name))
    value = _cell_value(refers_to, book.workbook)
    if value is None:
        raise Refused("X1", f"{part.name} is a defined name holding a formula, {refers_to}")
    place.marks.append(Note(MARK, "M5", f"{place.query.table.name}[{place.column}]",
                            f"defined name {part.name}: its value, {value_text(value)}, "
                            "written in "
                            "from its cell; move it to Parameters, so a change to it is "
                            "read by name"))
    return constant_hive(value)


def _cell_value(refers_to: str, workbook: Workbook) -> object:
    """The value of the one cell outside a Table a defined name refers to, such as
    `Summary!$B$3`, or None for anything else."""
    found = re.fullmatch(r"(?:'((?:[^']|'')+)'|([^!]+))!\$?([A-Z]{1,3})\$?(\d+)", refers_to)
    if found is None:
        return None
    sheet_name = (found.group(1) or "").replace("''", "'") or found.group(2)
    column = 0
    for letter in found.group(3):
        column = column * 26 + ord(letter) - 64
    for sheet in workbook.sheets:
        if sheet.title == sheet_name:
            value = sheet.cells.get((int(found.group(4)), column))
            if value is not None and not is_formula(value):
                return value
    return None


# --- Operators (F1, F6, F7, I2, I5) ---------------------------------------------------------


def operation_hive(part: Operation, place: Place) -> exp.Expression:
    """An operator as Hive: `+ - * /` as they are, `^` POWER, `&` CONCAT (F1), the comparisons
    as they are; a date plus or minus days, or a date minus a date (F6); and the patterns F7,
    I2 and I5 name."""
    special = _pattern_hive(part, place)
    if special is not None:
        return special
    if part.operator in ("=", "<>") and Constant("") in (part.left, part.right):
        return _empty_text_compare_hive(part, place)
    if part.operator == "&":
        return hive_call("CONCAT", [text_operand_hive(each, place)
                                    for each in _concatenated(part)])
    if part.operator == "^":
        return hive_call("POWER", [hive_of(part.left, place), hive_of(part.right, place)])
    kind = ARITHMETIC.get(part.operator) or COMPARISONS[part.operator]
    return binary(kind, hive_of(part.left, place), hive_of(part.right, place))


def _empty_text_compare_hive(part: Operation, place: Place) -> exp.Expression:
    """`x=""` or `x<>""`, which is whether x is blank: `x IS NULL` for a number or TRUE and
    FALSE, compared as text only where "" can stand beside its numbers; `x = ''` for a text or
    a date, a blank cell of it read as '' (M1)."""
    other = part.right if part.left == Constant("") else part.left
    kind_of_compare = COMPARISONS[part.operator]
    value = cell_as_it_is(other, place)
    kind = kind_in(value, place)
    if kind.holds not in (NUMBERS, TRUTHS):
        if isinstance(other, ThisRow):
            value = hive_of(other, place)
        return binary(kind_of_compare, value, exp.Literal.string(""))
    if not kind.empty:
        test = "p0 IS NULL" if part.operator == "=" else "p0 IS NOT NULL"
        return rule_hive(test, p0=value)
    text = rule_hive("CAST(p0 AS STRING)", p0=value)
    if kind.blank:
        text = hive_call("COALESCE", [text, exp.Literal.string("")])
    return binary(kind_of_compare, text, exp.Literal.string(""))


def _concatenated(part: FormulaPart) -> list[FormulaPart]:
    """Each part `&` joins, in order: `a & b & c` is a, b and c."""
    if isinstance(part, Operation) and part.operator == "&":
        return _concatenated(part.left) + _concatenated(part.right)
    return [part]


def _pattern_hive(part: Operation, place: Place) -> exp.Expression | None:
    """The Hive of an operation one of file 11's patterns names, or None for any other: two
    -IFS forms added (I2), a COUNTIFS or a SUMPRODUCT plus 1 (I5), the first of a month or the
    Monday of a week (F7), and a date's days (F6)."""
    if part.operator == "+":
        merged = merged_ifs(part)
        if merged is not None:
            return hive_of(merged, place)
        if is_number(part.right, 1):
            ranked = _ranked_form(part.left, place)
            if ranked is not None:
                return counted_rank_hive(ranked, place)
        first = _month_or_week_start(part, place)
        if first is not None:
            return first
    if part.operator in ("+", "-"):
        return _date_arithmetic(part, place)
    return None


def is_number(part: FormulaPart, number: float) -> bool:
    """Whether a part is the number `number`, `-1` as Excel writes it among them."""
    if isinstance(part, Negative):
        return is_number(part.operand, -number)
    return (isinstance(part, Constant) and not isinstance(part.value, (bool, str))
            and part.value == number)


def _month_or_week_start(part: Operation, place: Place) -> exp.Expression | None:
    """EOMONTH(d,-1)+1, the first of d's month, and d-WEEKDAY(d,2)+1, the Monday of its week
    (F7)."""
    if not is_number(part.right, 1):
        return None
    left = part.left
    if isinstance(left, Call) and left.name == "EOMONTH" and len(left.args) == 2 and (
            is_number(left.args[1], -1)):
        return rule_hive("CAST(TRUNC(p0, 'MM') AS STRING)", p0=as_date(left.args[0], place))
    if isinstance(left, Operation) and left.operator == "-" and isinstance(left.right, Call):
        weekday = left.right
        if weekday.name == "WEEKDAY" and len(weekday.args) == 2 and (
                is_number(weekday.args[1], 2) and weekday.args[0] == left.left):
            return rule_hive("CAST(NEXT_DAY(DATE_ADD(p0, 7 * -1), 'MO') AS STRING)",
                           p0=as_date(left.left, place))
    return None


def _date_arithmetic(part: Operation, place: Place) -> exp.Expression | None:
    """A date plus or minus days, DATE_ADD(d, n) and DATE_SUB(d, n), and a date minus a date,
    DATEDIFF(b, a) (F6); None where neither side is a date."""
    left_date, right_date = is_date(part.left, place), is_date(part.right, place)
    if left_date and right_date and part.operator == "-":
        return hive_call("DATEDIFF", [as_date(part.left, place), as_date(part.right, place)])
    if left_date and not right_date:
        name = "DATE_ADD" if part.operator == "+" else "DATE_SUB"
        return hive_call(name, [as_date(part.left, place), hive_of(part.right, place)])
    if right_date and not left_date and part.operator == "+":
        return hive_call("DATE_ADD", [as_date(part.right, place), hive_of(part.left, place)])
    return None


def is_date(part: FormulaPart, place: Place) -> bool:
    """Whether a part is a date: a typed column of the row whose values are dates, as dates or
    as text; a formula column whose formula is one; or a date a function, a lookup or `+`
    gives."""
    if isinstance(part, ThisRow):
        return is_own(part.table, place) and _cell_is_date(part, place)
    if isinstance(part, Call):
        return _call_is_date(part, place)
    if isinstance(part, Operation) and part.operator in ("+", "-"):
        return is_date(part.left, place) != is_date(part.right, place)
    return False


def _cell_is_date(part: ThisRow, place: Place) -> bool:
    """Whether this row's cell is a date: a typed column's, or a formula column's."""
    column = column_named(place.query.table, part.column)
    if column is None or column.header in place.columns_asked_if_date:
        return False
    if column.kind == TYPED:
        return typed_column_kind(column, place).holds in (DATES, TEXT_DATES)
    formulas = [cell for cell in column.cells if is_formula(cell)]
    inner = replace(place,
                    columns_asked_if_date=(*place.columns_asked_if_date, column.header))
    return bool(formulas) and _formula_is_date(formulas[0], inner)


def _call_is_date(call: Call, place: Place) -> bool:
    """Whether a function gives a date: one that makes one; a lookup of a column of dates; or
    one giving one of several values, where each is a date or ""."""
    if call.name in ("DATE", "TODAY", "EOMONTH", "EDATE"):
        return True
    if call.name in ("XLOOKUP", "VLOOKUP", "INDEX"):
        return _lookup_is_date(call, place)
    if call.name in ("IF", "SWITCH"):
        values = list(call.args[1:])
        if call.name == "SWITCH":
            values = values[1::2] + values[len(values) - len(values) % 2:]
    elif call.name == "IFS":
        values = list(call.args[1::2])
    elif call.name in ("IFERROR", "IFNA", "MIN", "MAX"):
        values = list(call.args)
    else:
        return False
    return _are_dates(values, place)


def _are_dates(values: list[FormulaPart], place: Place) -> bool:
    """Whether each of several values is a date, or "", a blank beside one. A date held as 8
    digits of text is none here, as nothing makes it one."""
    dates = [value for value in values if value != Constant("")]
    for value in dates:
        if is_typed_cell(value, place):
            column = column_named(place.query.table, value.column)
            if typed_column_kind(column, place).holds != DATES:
                return False
        elif not is_date(value, place):
            return False
    return bool(dates)


def _lookup_is_date(call: Call, place: Place) -> bool:
    """Whether a lookup gives a date: the column it takes holds them, and what an XLOOKUP gives
    for none found is one or ""."""
    if call.name == "VLOOKUP":
        table, column = _vlookup_column(call, place)
    else:
        result = argument_given(call, 2 if call.name == "XLOOKUP" else 0)
        if not isinstance(result, WholeColumn):
            return False
        table = table_named(result.table, place)
        column = column_named(table, result.column)
    if table is None or column is None:
        return False
    kind = table_kinds(table, place.query.book).get(hive_name(column.header), ColumnKind())
    values = []
    if call.name == "XLOOKUP" and argument_given(call, 3) not in (None, Constant("")):
        values.append(argument_given(call, 3))
    return kind.holds == DATES and (not values or _are_dates(values, place))


def _vlookup_column(call: Call, place: Place) -> tuple[Table | None, Column | None]:
    """The Table a VLOOKUP reads, None where it names none, and its column by its number, None
    where it has none of that number."""
    table_part, number = argument_given(call, 1), argument_given(call, 2)
    table = None
    if isinstance(table_part, WholeTable):
        table = table_named(table_part.table, place)
    elif isinstance(table_part, Name):
        table = table_named(table_part.name, place)
    if table is None or not isinstance(number, Constant) or not isinstance(number.value, int):
        return table, None
    if not 1 <= number.value <= len(table.columns):
        return table, None
    return table, table.columns[number.value - 1]


def _formula_is_date(formula: str, place: Place) -> bool:
    try:
        return is_date(read_formula(formula), place)
    except Refused:
        return False


def _is_date_value(value: object) -> bool:
    if isinstance(value, datetime.datetime):
        return True
    return isinstance(value, str) and bool(ISO_DATE.fullmatch(value) or TEXT_DATE.fullmatch(
        value))


def as_date(part: FormulaPart, place: Place) -> exp.Expression:
    """A part a formula reads as a date. A typed column of dates held as text, such as
    20260911, is made one inside this formula, marked "text date" (M3); any other part is as
    it is."""
    if isinstance(part, ThisRow) and is_own(part.table, place):
        column = column_named(place.query.table, part.column)
        if column is not None and column.kind == TYPED and (
                typed_column_kind(column, place).holds == TEXT_DATES):
            return text_date(row_cell_hive(part.column, place), column.header, place)
    return hive_of(part, place)


def text_date(column: exp.Expression, header: str, place: Place) -> exp.Expression:
    """A date held as 8 digits of text, as ISO's text, marked "text date" (M3)."""
    place.marks.append(Note(MARK, "M3", f"{place.query.table.name}[{place.column}]",
                            f"text date: {header} holds dates as text, such as 20260911, made "
                            "a date only inside this formula"))
    return rule_hive("CONCAT(SUBSTR(p0, 1, 4), '-', SUBSTR(p0, 5, 2), '-', SUBSTR(p0, 7, 2))",
                   p0=column)


# --- The functions file 11 lists -------------------------------------------------------------


def call_arguments(call: Call, fewest: int, most: int) -> tuple[FormulaPart, ...]:
    """A call's arguments, refused unless there are as many as file 11's form of it has."""
    check_argument_count(call.name, len(call.args), fewest, most)
    return call.args


def check_argument_count(name: str, count: int, fewest: int, most: int) -> None:
    """Refuse a call of `name` with `count` arguments unless the form of it file 11 or file 12
    lists takes as many."""
    if not fewest <= count <= most:
        raise Refused("X1", f"{name} with {count} arguments isn't a form the Toolbox "
                            "converts")


def argument_given(call: Call, number: int) -> FormulaPart | None:
    """A call's argument `number`, counting from 0, or None where it is left out."""
    if number < len(call.args) and not isinstance(call.args[number], Omitted):
        return call.args[number]
    return None


@dataclass(frozen=True)
class HiveTwin:
    """A function Hive has as Excel's: its name in Hive, and the fewest and most arguments
    Excel's form of it takes."""

    name: str
    fewest: int
    most: int


# Functions Hive has, as they are or under another name (F4, F5), by their Excel name.
SAME_IN_HIVE = {
    "ROUND": HiveTwin("ROUND", 2, 2), "ABS": HiveTwin("ABS", 1, 1),
    "POWER": HiveTwin("POWER", 2, 2), "SQRT": HiveTwin("SQRT", 1, 1),
    "MOD": HiveTwin("PMOD", 2, 2), "INT": HiveTwin("FLOOR", 1, 1),
    "LEN": HiveTwin("LENGTH", 1, 1), "SUBSTITUTE": HiveTwin("REPLACE", 3, 3),
    "PROPER": HiveTwin("INITCAP", 1, 1), "UPPER": HiveTwin("UPPER", 1, 1),
    "LOWER": HiveTwin("LOWER", 1, 1),
    "IFERROR": HiveTwin("COALESCE", 2, 2), "IFNA": HiveTwin("COALESCE", 2, 2),
}
# Those that read every argument as text.
_READS_TEXTS = ("SUBSTITUTE", "PROPER", "UPPER", "LOWER")


def _same_in_hive(call: Call, place: Place) -> exp.Expression:
    """A function Hive has as Excel's: MOD as PMOD, INT as FLOOR, IFERROR as COALESCE, as a
    divide by 0 is NULL (F4); LEN as LENGTH, SUBSTITUTE as REPLACE, PROPER as INITCAP (F5)."""
    twin = SAME_IN_HIVE[call.name]
    args = call_arguments(call, twin.fewest, twin.most)
    if call.name == "LEN":
        return hive_call(twin.name, [text_hive(call, place)])
    if call.name in _READS_TEXTS:
        return hive_call(twin.name, [text_operand_hive(arg, place) for arg in args])
    return hive_call(twin.name, [hive_of(arg, place) for arg in args])


def cell_as_it_is(part: FormulaPart, place: Place) -> exp.Expression:
    """A part of a formula as its rule gives it, but this row's cell with its blank left as it
    is, NULL, with no mark, for a rule that says itself what a blank is there."""
    if isinstance(part, ThisRow):
        return hive_of(part, replace(place, blank_as_is=True))
    return hive_of(part, place)


def is_typed_cell(part: FormulaPart, place: Place) -> bool:
    """Whether a part is this row's cell of a typed column, the one kind Excel finds blank: a
    formula's cell never is."""
    if not isinstance(part, ThisRow) or not is_own(part.table, place):
        return False
    column = column_named(place.query.table, part.column)
    return column is not None and column.kind == TYPED


def condition_hive(part: FormulaPart, place: Place) -> exp.Expression:
    """A part a formula reads as a condition: a number is `n <> 0`, as Excel reads it, since
    Hive takes no number for one, and a date, a number to Excel and never 0, is `d IS NOT
    NULL` (F2)."""
    condition = cell_as_it_is(part, place)
    if kind_in(condition, place).holds == DATES:
        return rule_hive("p0 IS NOT NULL", p0=condition)
    if isinstance(part, ThisRow):
        condition = hive_of(part, place)
    if kind_in(condition, place).holds == NUMBERS:
        return binary(exp.NEQ, condition, exp.Literal.number("0"))
    return condition


def _and_hive(call: Call, place: Place) -> exp.Expression:
    """AND(a, b, c): `a AND b AND c`, a blank cell left out (F2)."""
    return all_of([_and_side(arg, place) for arg in call_arguments(call, 1, 255)])


def _and_side(part: FormulaPart, place: Place) -> exp.Expression:
    """One condition of an AND. A blank cell of numbers, dates or TRUE and FALSE is left out,
    TRUE there: `COALESCE(n <> 0, TRUE)`. In an OR one read as FALSE is left out already."""
    if not is_typed_cell(part, place):
        return condition_hive(part, place)
    cell = cell_as_it_is(part, place)
    kind = kind_in(cell, place)
    if not kind.blank or kind.holds in (TEXTS, TEXT_DATES):
        return condition_hive(part, place)
    if kind.holds == DATES:
        return exp.Boolean(this=True)
    if kind.holds != TRUTHS:
        cell = binary(exp.NEQ, cell, exp.Literal.number("0"))
    return hive_call("COALESCE", [cell, exp.Boolean(this=True)])


def _or_hive(call: Call, place: Place) -> exp.Expression:
    """OR(a, b): `(a OR b)`, bracketed, as AND joins before OR; a blank cell, read as 0 or
    FALSE, changes nothing, as Excel leaves it out (F2)."""
    sides = [condition_hive(arg, place) for arg in call_arguments(call, 1, 255)]
    joined = sides[0]
    for side in sides[1:]:
        joined = binary(exp.Or, joined, side)
    return exp.Paren(this=joined)


def _not_hive(call: Call, place: Place) -> exp.Expression:
    """NOT(x): `NOT x` (F2)."""
    (part,) = call_arguments(call, 1, 1)
    return exp.Not(this=operand_hive(condition_hive(part, place), exp.Not))


def _if_hive(call: Call, place: Place) -> exp.Expression:
    """IF as it is; with no third argument, FALSE where Excel gives it (F3)."""
    call_arguments(call, 2, 3)
    parts = [condition_hive(call.args[0], place),
             _if_value_hive(argument_given(call, 1), place)]
    if len(call.args) == 3:
        parts.append(_if_value_hive(argument_given(call, 2), place))
    else:
        parts.append(exp.Boolean(this=False))
    return hive_call("IF", parts)


def _if_value_hive(part: FormulaPart | None, place: Place) -> exp.Expression:
    """An IF's value; one left empty is 0, as Excel gives it."""
    if part is None:
        return exp.Literal.number("0")
    return hive_of(part, place)


def _ifs_case_hive(call: Call, place: Place) -> exp.Expression:
    """IFS(c1, v1, c2, v2): `CASE WHEN c1 THEN v1 WHEN c2 THEN v2 END` (F3)."""
    parts = call_arguments(call, 2, 254)
    if len(parts) % 2:
        raise Refused("X1", "IFS has a condition with no value")
    case = exp.Case()
    for number in range(0, len(parts), 2):
        case = case.when(condition_hive(parts[number], place),
                         hive_of(parts[number + 1], place))
    return case


def _switch_hive(call: Call, place: Place) -> exp.Expression:
    """SWITCH(x, "a", 1, 0): `CASE x WHEN 'a' THEN 1 ELSE 0 END` (F3)."""
    parts = call_arguments(call, 3, 254)
    case = exp.Case(this=hive_of(parts[0], place))
    pairs = parts[1:]
    for number in range(0, len(pairs) - 1, 2):
        case = case.when(hive_of(pairs[number], place), hive_of(pairs[number + 1], place))
    if len(pairs) % 2:
        case = case.else_(hive_of(pairs[-1], place))
    return case


def _isblank_hive(call: Call, place: Place) -> exp.Expression:
    """ISBLANK(x): `x IS NULL` (F4), the column as it is (M1)."""
    (part,) = call_arguments(call, 1, 1)
    return rule_hive("p0 IS NULL", p0=hive_of(part, replace(place, blank_as_is=True)))


def _least_or_greatest(call: Call, place: Place) -> exp.Expression:
    """MIN(a, b) and MAX(a, b) of one row's cells: LEAST and GREATEST, a blank left out, 0
    where each is blank (F4). A whole column's is file 23's T1."""
    parts = call_arguments(call, 1, 255)
    if len(parts) < 2 or any(isinstance(part, WholeColumn) for part in parts):
        raise Refused("T1", f"{call.name} of one value, or of a whole column beside other "
                            "values, isn't a form the Toolbox converts")
    cells = [cell_as_it_is(part, place) for part in parts]
    kinds = [kind_in(cell, place) for cell in cells]
    if call.name == "MAX" and any(kind.holds == DATES for kind in kinds):
        # A date is text to Hive, and a blank, read as '', is below every other.
        return hive_call("GREATEST", [
            hive_of(part, place) if isinstance(part, ThisRow) else cell
            for part, cell in zip(parts, cells, strict=True)])
    values = [value_with_empty_text_as_null(cell, kind)
              for cell, kind in zip(cells, kinds, strict=True)]
    left_out = [kind.empty or (kind.blank and is_typed_cell(part, place))
                for part, kind in zip(parts, kinds, strict=True)]
    name = "LEAST" if call.name == "MIN" else "GREATEST"
    picked = hive_call(name, _blanks_left_out(values, left_out))
    if all(left_out) and not any(kind.holds == DATES for kind in kinds):
        return hive_call("COALESCE", [picked, exp.Literal.number("0")])
    return picked


def _blanks_left_out(values: list[exp.Expression],
                     left_out: list[bool]) -> list[exp.Expression]:
    """The values of a LEAST or a GREATEST, which give NULL where any is, each that may be
    blank standing as another there, so it changes nothing: the first that is never blank, or
    each of the others in turn."""
    never = [value for value, may_be in zip(values, left_out, strict=True) if not may_be]
    found = []
    for number, value in enumerate(values):
        if left_out[number]:
            others = never[:1] or values[:number] + values[number + 1:]
            value = hive_call("COALESCE", [value, *others])
        found.append(value)
    return found


def text_hive(call: Call, place: Place) -> exp.Expression:
    """The one argument of LEN or TRIM as text: a number is `CAST(n AS STRING)`, as Hive 3's
    LENGTH and TRIM refuse one, marked, and a cell of it that can be blank is '' (F5)."""
    (part,) = call_arguments(call, 1, 1)
    text = text_operand_hive(part, place)
    if kind_in(text, place).holds == NUMBERS:
        text = rule_hive("CAST(p0 AS STRING)", p0=text)
    elif not is_typed_cell(part, place) or (
            kind_in(cell_as_it_is(part, place), place).holds != NUMBERS):
        return text
    place.marks.append(Note(MARK, "F5", f"{place.query.table.name}[{place.column}]",
                            f"{call.name} of a number: read as text with CAST, a blank as "
                            "'', since Hive refuses a number there; Hive writes a whole "
                            "number of a DOUBLE column as 2.0, where Excel shows 2"))
    return text


def _trim_hive(call: Call, place: Place) -> exp.Expression:
    """TRIM(x): `TRIM(REGEXP_REPLACE(x, ' +', ' '))` where the workbook's x holds two spaces
    together inside a text, or joining or SUBSTITUTE can put two together in it, as Excel's TRIM
    joins them; else TRIM(x), marked, as Hive's takes off outer spaces alone; a number as text
    (F5)."""
    text = text_hive(call, place)
    if kind_in(text, place).spaced:
        return rule_hive("TRIM(REGEXP_REPLACE(p0, ' +', ' '))", p0=text)
    place.marks.append(Note(MARK, "F5", f"{place.query.table.name}[{place.column}]",
                            "TRIM: Excel's also makes two spaces together inside a text one, "
                            "and Hive's doesn't; the workbook's rows hold none"))
    return hive_call("TRIM", [text])


def check_text_place(name: str, part: FormulaPart, lowest: int, place: Place) -> None:
    """Refuse a place or a count below `lowest` in LEFT, RIGHT or MID, where Excel gives
    #VALUE!; one worked out for each row is marked, as Hive gives a text there (F5)."""
    sign, number = 1, part
    if isinstance(part, Negative):
        sign, number = -1, part.operand
    if isinstance(number, Constant) and isinstance(number.value, (int, float)):
        if sign * number.value < lowest:
            raise Refused("F5", f"{name} with {value_text(sign * number.value)} is #VALUE! in "
                                "Excel")
        return
    place.marks.append(Note(MARK, "F5", f"{place.query.table.name}[{place.column}]",
                            f"{name}: where a row's place or count is below {lowest}, Excel "
                            "gives #VALUE! and Hive a text"))


def _left_or_right(call: Call, place: Place) -> exp.Expression:
    """LEFT(x, n): SUBSTR(x, 1, n); RIGHT(x, n): REVERSE(SUBSTR(REVERSE(x), 1, n)); n is 1 when
    it is left out (F5)."""
    call_arguments(call, 1, 2)
    text = text_operand_hive(call.args[0], place)
    count = exp.Literal.number("1")
    if argument_given(call, 1) is not None:
        check_text_place(call.name, call.args[1], 0, place)
        count = hive_of(call.args[1], place)
    if call.name == "LEFT":
        return hive_call("SUBSTR", [text, exp.Literal.number("1"), count])
    return rule_hive(LAST_LETTERS, p0=text, p1=count)


def _mid_hive(call: Call, place: Place) -> exp.Expression:
    """MID(x, s, n): SUBSTR(x, s, n) (F5)."""
    parts = call_arguments(call, 3, 3)
    check_text_place("MID", parts[1], 1, place)
    check_text_place("MID", parts[2], 0, place)
    return hive_call("SUBSTR", [text_operand_hive(parts[0], place),
                                *[hive_of(part, place) for part in parts[1:]]])


def _find_hive(call: Call, place: Place) -> exp.Expression:
    """FIND(a, x): INSTR(x, a); SEARCH(a, x): INSTR(LOWER(x), LOWER(a)), a text written in
    lower case (F5)."""
    sought, text = call_arguments(call, 2, 2)
    if call.name == "FIND":
        return hive_call("INSTR", [text_operand_hive(text, place), hive_of(sought, place)])
    lowered = hive_call("LOWER", [hive_of(sought, place)])
    if isinstance(sought, Constant) and isinstance(sought.value, str):
        lowered = exp.Literal.string(sought.value.lower())
    return hive_call("INSTR", [hive_call("LOWER", [text_operand_hive(text, place)]),
                               lowered])


def _isnumber_hive(call: Call, place: Place) -> exp.Expression:
    """ISNUMBER(FIND(..)) and ISNUMBER(SEARCH(..)): `INSTR(..) > 0` (F5)."""
    (part,) = call_arguments(call, 1, 1)
    if not isinstance(part, Call) or part.name not in ("FIND", "SEARCH"):
        raise Refused("X1", "ISNUMBER of anything but FIND or SEARCH isn't a form the "
                            "Toolbox converts")
    return rule_hive("p0 > 0", p0=_find_hive(part, place))


def _concat_hive(call: Call, place: Place) -> exp.Expression:
    """CONCATENATE and CONCAT: CONCAT (F5), a blank as '' (M1)."""
    parts = call_arguments(call, 1, 255)
    if any(isinstance(part, (WholeColumn, WholeTable)) for part in parts):
        raise Refused("X1", f"{call.name} of a whole column spills an array")
    return hive_call("CONCAT", [text_operand_hive(part, place) for part in parts])


def _textjoin_hive(call: Call, place: Place) -> exp.Expression:
    """TEXTJOIN(",", TRUE, a, b): CONCAT_WS(',', a, b) (F5)."""
    parts = call_arguments(call, 3, 255)
    if parts[1] != Constant(True):
        raise Refused("X1", "TEXTJOIN keeping empty cells isn't a form the Toolbox converts")
    return hive_call("CONCAT_WS", [hive_of(parts[0], place),
                                   *[text_operand_hive(part, place) for part in parts[2:]]])


def _value_hive(call: Call, place: Place) -> exp.Expression:
    """VALUE(x): CAST(x AS DOUBLE) (F5)."""
    (part,) = call_arguments(call, 1, 1)
    return rule_hive("CAST(p0 AS DOUBLE)", p0=hive_of(part, place))


def _date_part_hive(call: Call, place: Place) -> exp.Expression:
    """YEAR, MONTH, DAY as they are (F6), a text date made one (M3)."""
    (part,) = call_arguments(call, 1, 1)
    return hive_call(call.name, [as_date(part, place)])


def _date_hive(call: Call, place: Place) -> exp.Expression:
    """DATE(2026,9,1): '2026-09-01' (F6); DATE(YEAR(d), MONTH(d), 1), the first of d's month
    (F7); DATE(LEFT(x,4), MID(x,5,2), RIGHT(x,2)), a text date (M3)."""
    year, month, day = call_arguments(call, 3, 3)
    if all(isinstance(part, Constant) and isinstance(part.value, int)
           for part in (year, month, day)):
        try:
            return exp.Literal.string(datetime.date(year.value, month.value, day.value)
                                      .isoformat())
        except ValueError:
            raise Refused("X1", "its DATE is no day of the calendar") from None
    if (isinstance(year, Call) and isinstance(month, Call) and year.name == "YEAR"
            and month.name == "MONTH" and year.args == month.args and is_number(day, 1)):
        return rule_hive("CAST(TRUNC(p0, 'MM') AS STRING)", p0=as_date(year.args[0], place))
    text = _split_text_date(year, month, day)
    if text is not None:
        column = column_named(place.query.table, text.column)
        return text_date(row_cell_hive(text.column, place), column.header, place)
    raise Refused("X1", "this form of DATE isn't one the Toolbox converts")


def _split_text_date(year: FormulaPart, month: FormulaPart,
                     day: FormulaPart) -> ThisRow | None:
    """The column DATE(LEFT(x,4), MID(x,5,2), RIGHT(x,2)) reads, if `x` is one, else None."""
    pattern = (("LEFT", (Constant(4),)), ("MID", (Constant(5), Constant(2))),
               ("RIGHT", (Constant(2),)))
    columns = []
    for part, (name, rest) in zip((year, month, day), pattern, strict=True):
        if not isinstance(part, Call) or part.name != name or part.args[1:] != rest:
            return None
        columns.append(part.args[0])
    if not isinstance(columns[0], ThisRow) or columns.count(columns[0]) != 3:
        return None
    return columns[0]


def _today_hive(call: Call, place: Place) -> exp.Expression:
    """TODAY(): CURRENT_DATE (F6)."""
    call_arguments(call, 0, 0)
    return rule_hive("CURRENT_DATE")


def _datedif_hive(call: Call, place: Place) -> exp.Expression:
    """DATEDIF(a, b, "d"): DATEDIFF(b, a); "m": FLOOR(MONTHS_BETWEEN(b, a)); "y":
    FLOOR(MONTHS_BETWEEN(b, a) / 12) (F6)."""
    start, end, unit = call_arguments(call, 3, 3)
    days = {"d": "DATEDIFF(p1, p0)", "m": "FLOOR(MONTHS_BETWEEN(p1, p0))",
            "y": "FLOOR(MONTHS_BETWEEN(p1, p0) / 12)"}
    if not isinstance(unit, Constant) or str(unit.value).lower() not in days:
        raise Refused("X1", "DATEDIF in any unit but \"d\", \"m\" or \"y\" isn't a form the "
                            "Toolbox converts")
    return rule_hive(days[str(unit.value).lower()], p0=as_date(start, place),
                   p1=as_date(end, place))


def _eomonth_hive(call: Call, place: Place) -> exp.Expression:
    """EOMONTH(d, 0): LAST_DAY(d) (F6)."""
    day, months = call_arguments(call, 2, 2)
    if not is_number(months, 0):
        raise Refused("X1", "EOMONTH of any month but d's own isn't a form the "
                            "Toolbox converts")
    return hive_call("LAST_DAY", [as_date(day, place)])


def _edate_hive(call: Call, place: Place) -> exp.Expression:
    """EDATE(d, n): ADD_MONTHS(d, n), marked: a month's last day stays one (F6)."""
    day, months = call_arguments(call, 2, 2)
    place.marks.append(Note(MARK, "F6", f"{place.query.table.name}[{place.column}]",
                            "EDATE: Hive's ADD_MONTHS keeps a month's last day the last day, "
                            "as Excel's EDATE doesn't: 28 February and a month is 31 March "
                            "in Hive, 28 March in Excel"))
    return hive_call("ADD_MONTHS", [as_date(day, place), hive_of(months, place)])


def _weekday_hive(call: Call, place: Place) -> exp.Expression:
    """WEEKDAY(d): DAYOFWEEK(d), Sunday 1 in both (F6)."""
    call_arguments(call, 1, 2)
    if argument_given(call, 1) is not None and not is_number(call.args[1], 1):
        raise Refused("X1", "WEEKDAY counting from any day but Sunday isn't a form the "
                            "Toolbox converts")
    return hive_call("DAYOFWEEK", [as_date(call.args[0], place)])


def _text_hive(call: Call, place: Place) -> exp.Expression:
    """TEXT(d, "yyyy-mm"): DATE_FORMAT(d, 'yyyy-MM') (F6)."""
    day, shown = call_arguments(call, 2, 2)
    if not isinstance(shown, Constant) or not isinstance(shown.value, str):
        raise Refused("X1", "TEXT with a format that isn't a text isn't a form the "
                            "Toolbox converts")
    pattern = shown.value
    if re.search(r"[^ymd\-/. ,]", pattern.lower()) or not re.search(r"[ymd]", pattern.lower()):
        raise Refused("X1", f"TEXT in the format {pattern} isn't one the Toolbox converts")
    return hive_call("DATE_FORMAT", [as_date(day, place),
                                     exp.Literal.string(_hive_date_format(pattern.lower()))])


def _hive_date_format(pattern: str) -> str:
    """An Excel date format, in lower case, as Hive's DATE_FORMAT writes it: mm is MM."""
    found = []
    at = 0
    while at < len(pattern):
        for excel, hive in DATE_LETTERS:
            if pattern.startswith(excel, at):
                found.append(hive)
                at += len(excel)
                break
        else:
            found.append(pattern[at])
            at += 1
    return "".join(found)


# --- Lookups (F8, M2, M4) -------------------------------------------------------------------


def _xlookup_hive(call: Call, place: Place) -> exp.Expression:
    """XLOOKUP(k, t[a], t[b]): LEFT JOIN t ON k = t.a, then t.b; its fourth argument, v:
    COALESCE(.., v) (F4, F8)."""
    parts = call_arguments(call, 3, 6)
    key, match, result = parts[:3]
    if argument_given(call, 4) is not None or argument_given(call, 5) is not None:
        raise Refused("X1", "XLOOKUP with a match or search mode isn't a form the "
                            "Toolbox converts")
    if not isinstance(match, WholeColumn) or not isinstance(result, WholeColumn) or (
            match.table.lower() != result.table.lower()):
        raise Refused("X1", "XLOOKUP is read from two columns of one Table")
    value = lookup_hive(key, match.table, match.column, result.column, place)
    fallback = argument_given(call, 3)
    if fallback is not None:
        value = hive_call("COALESCE", [value, hive_of(fallback, place)])
    return value


def _vlookup_hive(call: Call, place: Place) -> exp.Expression:
    """VLOOKUP(k, t, n, FALSE): t's column n, joined on its first (F8); with TRUE, 1 or no
    fourth argument, the exact match, marked "approximate" (M2)."""
    key, _, number = call_arguments(call, 3, 4)[:3]
    table, column = _vlookup_column(call, place)
    if table is None or not isinstance(number, Constant) or not isinstance(number.value, int):
        raise Refused("X1", "VLOOKUP is read from a Table and a column's number")
    if column is None:
        raise Refused("X1", f"VLOOKUP reads column {number.value} of {table.name}, which "
                            "it doesn't have")
    exact = argument_given(call, 3)
    if exact is None or not (exact == Constant(False) or is_number(exact, 0)):
        _mark_approximate(place)
    return lookup_hive(key, table.name, table.columns[0].header,
                       column.header, place)


def _index_hive(call: Call, place: Place) -> exp.Expression:
    """INDEX(t[b], MATCH(k, t[a], 0)): as XLOOKUP (F8); MATCH with 1 or none, the exact
    match, marked "approximate" (M2)."""
    result, row = call_arguments(call, 2, 2)
    if not isinstance(row, Call) or row.name != "MATCH" or not isinstance(result, WholeColumn):
        raise Refused("X1", "INDEX is read with MATCH, as INDEX(t[b], MATCH(k, t[a], 0))")
    key, match = call_arguments(row, 2, 3)[:2]
    kind = argument_given(row, 2)
    if kind is not None and is_number(kind, -1):
        raise Refused("X1", "MATCH with -1 isn't a form the Toolbox converts")
    if kind is None or not is_number(kind, 0):
        _mark_approximate(place)
    if not isinstance(match, WholeColumn) or match.table.lower() != result.table.lower():
        raise Refused("X1", "INDEX and MATCH are read from two columns of one Table")
    return lookup_hive(key, match.table, match.column, result.column, place)


def _mark_approximate(place: Place) -> None:
    place.marks.append(Note(MARK, "M2", f"{place.query.table.name}[{place.column}]",
                            "approximate: its lookup matches the nearest smaller key in Excel, "
                            "and is written as the exact match"))


def lookup_hive(key: FormulaPart, table_name: str, match: str, result: str,
              place: Place) -> exp.Expression:
    """Column `result` of the Table `table_name`'s row whose `match` is this row's `key`: a
    LEFT JOIN of it, one a key (F8), marked "repeated key" where its key repeats in the
    workbook (M4). A lookup into Parameters by a name is its value, written in."""
    table = table_named(table_name, place)
    if table.name.lower() == PARAMETERS.lower():
        return parameter_value(key, place)
    if is_own(table.name, place) or table.name.lower() == KEYS.lower():
        raise Refused("X1", f"a lookup into {table.name} isn't a form the Toolbox converts")
    matched, wanted = column_named(table, match), column_named(table, result)
    if matched is None or wanted is None:
        raise Refused("X1", f"its lookup reads a column {table.name} doesn't have",
                      Slip(table.name, match if matched is None else result))
    if Piece(EXCEL_TABLE, table.name) not in place.query.book.reads:
        raise Refused("X1", f"it reads {table.name}, which has no Hive")
    key_hive = hive_of(key, place)
    join = _lookup_join(table, matched.header, key_hive, place.query)
    values = [cell for cell in matched.cells if cell is not None]
    if len(values) != len(set(values)):
        place.marks.append(Note(MARK, "M4", f"{place.query.table.name}[{place.column}]",
                                f"repeated key: {matched.header} repeats in {table.name}, "
                                "where Excel takes the first match and a LEFT JOIN every one"))
    return column_hive(wanted.header, join.alias)


def _lookup_join(table: Table, match: str, key: exp.Expression, query: TableQuery) -> Lookup:
    """The LEFT JOIN of `table` on `match` for `key`: one already there, or a new one."""
    for join in query.joins:
        if isinstance(join, Lookup) and join.table is table and join.column == match and (
                join.key == key):
            return join
    alias = free_alias(table.name, query.taken)
    query.taken.add(alias)
    join = Lookup(alias, table, match, key)
    query.joins.append(join)
    return join


def parameter_value(key: FormulaPart, place: Place) -> exp.Expression:
    """A value of Parameters looked up by its name: the value, written into the Hive, and said
    in the map: change it in Parameters and the table won't follow (F8)."""
    parameters = table_named(PARAMETERS, place)
    if not isinstance(key, Constant) or len(parameters.columns) < 2:
        raise Refused("X1", "Parameters is read by a value's name, such as \"rate\"")
    for name, value in zip(parameters.columns[0].cells, parameters.columns[1].cells,
                           strict=True):
        if str(name).lower() == str(key.value).lower():
            place.query.notes.append(Note(
                WRITTEN_IN, "F8", f"{place.query.table.name}[{place.column}]",
                f"{name}, {value_text(value)}, from Parameters: change it in Parameters and "
                "the table won't follow"))
            return constant_hive(value)
    raise Refused("X1", f"Parameters has no value named {key.value}")


# --- -IF(S) forms, RANK and SUMPRODUCT (F9, F10, I1 to I6) ----------------------------------


@dataclass
class IfsForm:
    """An -IF(S) form, read: its aggregate, the column it adds up (None for a count), and each
    (column, criteria) pair it matches on, all of one Table."""

    aggregate: str
    table: str
    value: str | None
    pairs: list[tuple[str, FormulaPart]]


def read_ifs(call: Call) -> IfsForm:
    """An -IF(S) form's parts: SUMIFS(t[v], t[a], [@a], ...), COUNTIFS(t[a], [@a], ...),
    SUMIF and AVERAGEIF(t[a], [@a], t[v]), and COUNTIF(t[a], [@a]), the -IFS form with one
    match (F9)."""
    args = list(call.args)
    value: FormulaPart | None = None
    if call.name in ("SUMIF", "AVERAGEIF"):
        call_arguments(call, 2, 3)
        value = args[2] if len(args) == 3 else args[0]
        args = args[:2]
    elif call.name == "COUNTIF":
        call_arguments(call, 2, 2)
    elif call.name != "COUNTIFS":
        call_arguments(call, 3, 255)
        value, args = args[0], args[1:]
    if not args or len(args) % 2:
        raise Refused("X1", f"{call.name} has a column with no criteria")
    columns = [value, *args[0::2]] if value is not None else args[0::2]
    if not all(isinstance(column, WholeColumn) for column in columns) or len(
            {column.table.lower() for column in columns}) > 1:
        raise Refused("X1", f"{call.name} reads whole columns of one Table")
    pairs = [(column.column, criteria) for column, criteria in zip(args[0::2], args[1::2],
                                                                    strict=True)]
    return IfsForm(IFS_FORMS[call.name], columns[0].table,
                   value.column if value is not None else None, pairs)


def _ifs_form_hive(call: Call, place: Place) -> exp.Expression:
    """An -IF(S) form: over its own Table, a window, PARTITION BY each column matched on this
    row's (F9), ordered on one compared with this row's for a running total (I5); over another,
    a LEFT JOIN of its totals by group (F9). COALESCE(.., 0) but for AVERAGEIFS."""
    return _form_hive(read_ifs(call), place)


def _form_hive(form: IfsForm, place: Place) -> exp.Expression:
    """An -IF(S) form, once read, over its own Table or another."""
    as_is = replace(place, blank_as_is=True)
    if is_own(form.table, place):
        return _window_ifs(form, as_is)
    return _joined_ifs(form, as_is)


def criteria_condition(column: exp.Expression, criteria: FormulaPart,
                       place: Place) -> exp.Expression:
    """An -IF(S) form's condition on `column` (I1): "x" `s = 'x'`; ">10" and the like that
    comparison; "<>x" `(s <> 'x' OR s IS NULL)`; "<>" alone `s IS NOT NULL`; a wildcard
    `LOWER(s) LIKE` (I4); two values `s IN (..)` (I2)."""
    if isinstance(criteria, AnyOf):
        return exp.In(this=column, expressions=[constant_hive(value.value)
                                                for value in criteria.values])
    value = _criteria_value(criteria, place)
    if not isinstance(value, str):
        return binary(exp.EQ, column, constant_hive(value))
    operator, text = re.fullmatch(r"(<>|<=|>=|<|>|=)?(.*)", value, re.DOTALL).groups()
    if "~" in text:
        raise Refused("X1", "a criteria with ~ isn't a form the Toolbox converts")
    if not text:
        if operator == "<>":
            return rule_hive("p0 IS NOT NULL", p0=column)
        raise Refused("X1", "a criteria matching a blank isn't a form the Toolbox converts")
    if "*" in text or "?" in text:
        return _wildcard_condition(column, operator, text)
    literal = _criteria_literal(text)
    if operator == "<>":
        return rule_hive("(p0 <> p1 OR p0 IS NULL)", p0=column, p1=literal)
    return binary(COMPARISONS[operator or "="], column, literal)


def _criteria_value(criteria: FormulaPart, place: Place) -> object:
    """A criteria's value: a constant, or a value written in, such as a defined name's."""
    if isinstance(criteria, Constant):
        return criteria.value
    joined = _concatenated(criteria)
    if len(joined) > 1 and all(isinstance(part, Constant) for part in joined):
        return "".join(value_text(part.value) for part in joined)
    expression = hive_of(criteria, place)
    if isinstance(expression, exp.Literal):
        return expression.this if expression.is_string else float(expression.this)
    raise Refused("X1", "its criteria is no value the Toolbox reads")


def _criteria_literal(text: str) -> exp.Expression:
    if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
        return exp.Literal.number(text)
    return exp.Literal.string(text)


def _wildcard_condition(column: exp.Expression, operator: str | None,
                        text: str) -> exp.Expression:
    """A wildcard, "*ail*": `LOWER(s) LIKE '%ail%'`, as Excel ignores case (I4)."""
    if operator not in (None, "="):
        raise Refused("X1", "a wildcard with a comparison isn't a form the Toolbox converts")
    pattern = text.lower().replace("%", "\\%").replace("_", "\\_")
    pattern = pattern.replace("*", "%").replace("?", "_")
    return rule_hive("LOWER(p0) LIKE p1", p0=column, p1=exp.Literal.string(pattern))


def _this_row_compared(criteria: FormulaPart) -> tuple[str, FormulaPart] | None:
    """A criteria compared with this row, as ">="&[@d]: the comparison and the part, or
    None."""
    if isinstance(criteria, Operation) and criteria.operator == "&" and isinstance(
            criteria.left, Constant) and criteria.left.value in COMPARISONS and not (
            isinstance(criteria.right, Constant)):
        return str(criteria.left.value), criteria.right
    return None


def _is_this_row_value(criteria: FormulaPart) -> bool:
    """Whether a criteria is a value of this row, such as [@a], not a value to match."""
    joined = _concatenated(criteria)
    if all(isinstance(part, Constant) for part in joined):
        return False
    return not isinstance(criteria, (AnyOf, Name)) and _this_row_compared(criteria) is None


def _window_ifs(form: IfsForm, place: Place) -> exp.Expression:
    """An -IF(S) form over its own Table: `SUM(CASE WHEN s = 'x' THEN v END) OVER (PARTITION
    BY a)` (F9); `t[d], "<="&[@d]` a running total, ties included (I5). Any other criteria
    comparing a row with this one is I1's, joined (`_compared_ifs`)."""
    if not _is_window_form(form, place):
        return _compared_ifs(form, place.query.table, place)
    rows = replace(place, row_table=place.query.table.name)
    partitions, conditions, order = [], [], None
    for header, criteria in form.pairs:
        compared = _this_row_compared(criteria)
        if compared is not None:
            order = window_order(this_row(header, place), compared[0] == ">=")
        elif _is_this_row_value(criteria):
            partitions.append(this_row(header, place))
        else:
            conditions.append(criteria_condition(this_row(header, place), criteria, rows))
    total = _conditional_aggregate(form, conditions, rows)
    window = exp.Window(this=total, partition_by=partitions or None, over="OVER")
    if order is not None:
        window.set("order", exp.Order(expressions=[order]))
        window.set("spec", exp.WindowSpec(kind="RANGE", start="UNBOUNDED",
                                          start_side="PRECEDING", end="CURRENT ROW"))
        return window
    if form.aggregate in ("SUM", "MAX", "MIN"):
        return hive_call("COALESCE", [window, exp.Literal.number("0")])
    return window


def _is_matched_cell(criteria: FormulaPart, header: str, place: Place) -> bool:
    """Whether a criteria is this row's own cell of column `header`, as `t[a], [@a]`."""
    return (isinstance(criteria, ThisRow) and is_own(criteria.table, place)
            and criteria.column.lower() == header.lower())


def _is_window_form(form: IfsForm, place: Place) -> bool:
    """Whether an -IF(S) form over its own Table is a window: each column matched on this
    row's own cell of it (F9), and at most one compared with this row's, "<=" or ">=" on the
    same column, a running total (I5)."""
    compared = 0
    for header, criteria in form.pairs:
        found = _this_row_compared(criteria)
        if found is not None:
            compared += 1
            if found[0] not in ("<=", ">=") or not _is_matched_cell(found[1], header, place):
                return False
        elif _is_this_row_value(criteria) and not _is_matched_cell(criteria, header, place):
            return False
    return compared <= 1


def _conditional_aggregate(form: IfsForm, conditions: list[exp.Expression],
                           place: Place) -> exp.Expression:
    """The aggregate of an -IF(S) form over the rows its conditions keep: COUNT(*) with none,
    else `COUNT(CASE WHEN .. THEN 1 END)`, and `SUM(CASE WHEN .. THEN v END)`."""
    total = rule_hive("COUNT(*)")
    if form.value is not None:
        value = _whole_column_hive(WholeColumn(form.table, form.value), place)
        table = table_named(form.table, place)
        kind = whole_column_kind(table, column_named(table, form.value), place)
        total = hive_call(form.aggregate, [_ordered_value(value, kind, form.aggregate)])
    if conditions:
        return _aggregate_of_kept_rows(total, all_of(conditions))
    return total


def _ordered_value(value: exp.Expression, kind: ColumnKind, aggregate: str) -> exp.Expression:
    """What a MIN or a MAX reads: numbers that are text to Hive made numbers, as it orders
    text by its letters; any other aggregate's column as it is."""
    if aggregate in ("MIN", "MAX"):
        return value_with_empty_text_as_null(value, kind)
    return value


def _aggregate_of_kept_rows(total: exp.Expression,
                            condition: exp.Expression) -> exp.Expression:
    """An -IF(S) form's aggregate of a column, or its COUNT(*), over only the rows `condition`
    keeps: `SUM(CASE WHEN .. THEN v END)`, `COUNT(CASE WHEN .. THEN 1 END)` (F9). The one
    place a total is put over the rows its conditions keep, for `_conditional_aggregate` and
    for the totals `totals_read` merges into one join."""
    kept = total.copy()
    value = kept.this
    if isinstance(value, exp.Star):
        value = exp.Literal.number("1")
    kept.set("this", exp.Case().when(condition.copy(), value))
    return kept


def _joined_ifs(form: IfsForm, place: Place) -> exp.Expression:
    """An -IF(S) form over another Table: a LEFT JOIN of `(SELECT a, SUM(v) AS total FROM t
    WHERE s = 'x' GROUP BY a)` on this row's a, its total COALESCE(.., 0) but for AVERAGEIFS
    (F9)."""
    table = table_named(form.table, place)
    if table.name.lower() in (PARAMETERS.lower(), KEYS.lower()):
        raise Refused("X1", f"an -IFS form over {table.name} isn't one the Toolbox converts")
    if Piece(EXCEL_TABLE, table.name) not in place.query.book.reads:
        raise Refused("X1", f"it reads {table.name}, which has no Hive")
    rows = replace(place, row_table=table.name)
    keys, conditions = [], []
    for header, criteria in form.pairs:
        if column_named(table, header) is None:
            raise Refused("X1", f"it reads {table.name}[{header}], which {table.name} doesn't "
                                "have", Slip(table.name, header))
        if _this_row_compared(criteria) is not None:
            return _compared_ifs(form, table, place)
        column = column_named(table, header).header
        if _is_this_row_value(criteria):
            keys.append((column, hive_of(criteria, place)))
        else:
            conditions.append(criteria_condition(column_hive(column), criteria, rows))
    total = _conditional_aggregate(form, [], rows)
    where = all_of(conditions) if conditions else None
    return totals_read(table, keys, where, total, form.aggregate != "AVG", place)


def totals_read(table: Table, keys: list[tuple[str, exp.Expression]],
                where: exp.Expression | None, total: exp.Expression, zero_for_none: bool,
                place: Place) -> exp.Expression:
    """A total of another Table, read from its join: one with the same groups, or a new one.
    Hive works out a read of a Table each time, so totals grouped alike share one read
    (ticket 17): its WHERE while they share their conditions, else each total over the rows
    its own conditions keep. COALESCE(.., 0) where Excel gives 0 for no row (F9)."""
    join = None
    for each in place.query.joins:
        if isinstance(each, Totals) and each.table is table and each.keys == keys:
            join = each
    if join is None:
        alias = free_alias("c", place.query.taken)
        place.query.taken.add(alias)
        join = Totals(alias, table, keys, where)
        place.query.joins.append(join)
    elif join.where != where:
        if join.where is not None:
            for each in join.totals:
                each.set("this", _aggregate_of_kept_rows(each.this, join.where))
            join.where = None
        if where is not None:
            total = _aggregate_of_kept_rows(total, where)
    name = hive_name(place.column)
    # A total named like a column it is grouped on would be read as that column.
    taken = {each.alias.lower() for each in join.totals}
    taken |= {hive_name(header).lower() for header, _ in keys}
    number = 2
    while name.lower() in taken:
        name = f"{hive_name(place.column).strip('<>')}_{number}"
        number += 1
    join.totals.append(exp.alias_(total, identifier(name)))
    read = column_hive(name, join.alias)
    if zero_for_none:
        return hive_call("COALESCE", [read, exp.Literal.number("0")])
    return read


def _compared_ifs(form: IfsForm, table: Table, place: Place) -> exp.Expression:
    """An -IF(S) form whose criteria compare `table`'s rows with this row, as `t[d],
    ">="&[@d]` does, where no window can (I1): `(SELECT k.id, SUM(u.v) AS total FROM <this
    Table> k JOIN t u ON u.d >= k.d GROUP BY k.id)`, joined back to this row on its key
    columns, COALESCE(.., 0) but for AVERAGEIFS."""
    query = place.query
    own = table is query.table
    if not own and Piece(EXCEL_TABLE, table.name) not in query.book.reads:
        raise Refused("X1", f"it reads {table.name}, which has no Hive")
    keys = row_keys(place)
    conditions = [_paired_condition(header, criteria, table, own, place)
                  for header, criteria in form.pairs]
    total = rule_hive("COUNT(*)")
    if form.value is not None:
        value = _paired_column(table, form.value, own)
        kind = whole_column_kind(table, column_named(table, form.value), place)
        total = hive_call(form.aggregate, [_ordered_value(value, kind, form.aggregate)])
    name = identifier(place.column)
    groups = [column_hive(key.header, "k") for key in keys]
    read = query.base if own else query.book.reads[Piece(EXCEL_TABLE, table.name)]
    totals = exp.select(*groups, exp.alias_(total, name)).from_(_aliased(query.base, "k"))
    totals = totals.join(exp.Join(this=_aliased(read, "u"), on=all_of(conditions)))
    alias = free_alias("c", query.taken)
    query.taken.add(alias)
    query.joins.append(RowTotals(alias, totals.group_by(*[group.copy() for group in groups]),
                                 [key.header for key in keys]))
    found = exp.Column(this=name.copy(), table=exp.Identifier(this=alias))
    if form.aggregate == "AVG":
        return found
    return hive_call("COALESCE", [found, exp.Literal.number("0")])


def row_keys(place: Place) -> list[Column]:
    """The columns that tell a Table's rows apart, to match a total back to its row (I1): its
    Keys row's (V1), or else every typed column, said (V2). Refused where the workbook's rows
    repeat on them, or one is blank in a row, as a total can't be matched back to that row;
    marked where a query's steps make the rows, which the workbook can't show to repeat or to
    have a blank."""
    table = place.query.table
    keys = key_columns(table, place)
    if not keys:
        keys = [column for column in table.columns if column.kind == TYPED]
        place.marks.append(Note(MARK, "V2", f"{table.name}[{place.column}]",
                                "no Keys row names its Table, so its total is matched back to "
                                "each row on every typed column"))
    rows = list(zip(*[key.cells for key in keys], strict=True))
    from_steps = [key for key in keys if steps_kind(key.header, table, place.query.book)]
    if from_steps:
        # What stands in a Table a query loads says nothing of the rows its steps give, so
        # it can neither refuse the total nor clear it: the mark says when it is right.
        rows = []
        place.marks.append(Note(MARK, "I1", f"{table.name}[{place.column}]",
                                f"its total is right only where no two rows of {table.name}'s "
                                f"query share {in_words([key.header for key in keys])}"))
    if not keys or len(set(rows)) != len(rows):
        raise Refused("I1", f"its rows repeat on {in_words([key.header for key in keys])}, so "
                            "a total comparing rows with this one can't be matched back to one "
                            "row")
    _refuse_or_mark_blank_keys(keys, from_steps, place)
    return keys


def _refuse_or_mark_blank_keys(keys: list[Column], from_steps: list[Column],
                               place: Place) -> None:
    """Refuse a total matched back to its row on a column that is blank in one, as a blank
    matches none; where a query's step only may leave it blank, mark it instead (I1)."""
    may_be, always = [], []
    for key in keys:
        kind = typed_column_kind(key, place)
        if not kind.blank:
            continue
        if key in from_steps and (kind.holds != NOTHING or kind.empty):
            may_be.append(key.header)
        else:
            always.append(key.header)
    if always:
        raise Refused("I1", f"a row has a blank in {in_words(always)}, so a total comparing "
                            "rows with this one can't be matched back to it")
    if may_be:
        place.marks.append(Note(MARK, "I1", f"{place.query.table.name}[{place.column}]",
                                f"its total is wrong in a row with a blank in "
                                f"{in_words(may_be, 'or')}, which it can't be matched back to"))


def _paired_condition(header: str, criteria: FormulaPart, table: Table, own: bool,
                      place: Place) -> exp.Expression:
    """One criteria of a joined -IF(S) form, on `table`'s column `header` as `u`: compared
    with this row's typed column as `k` (I1), matched on it, or a condition (I1, I4)."""
    column = _paired_column(table, header, own)
    compared = _this_row_compared(criteria)
    if compared is not None:
        operator, part = compared
        value = _paired_row_column(part, place)
        if operator == "<>":
            return rule_hive("(p0 <> p1 OR p0 IS NULL)", p0=column, p1=value)
        return binary(COMPARISONS[operator], column, value)
    if _is_this_row_value(criteria):
        return binary(exp.EQ, column, _paired_row_column(criteria, place))
    return criteria_condition(column, criteria, place)


def _paired_column(table: Table, header: str, own: bool) -> exp.Column:
    """`table`'s column `header` as a joined -IF(S) form reads it, as `u`: of its own Table, a
    typed column alone, as its FROM holds no other."""
    column = column_named(table, header)
    if column is None:
        raise Refused("X1", f"it reads {table.name}[{header}], which {table.name} doesn't have",
                      Slip(table.name, header))
    if own and column.kind != TYPED:
        raise Refused("I1", f"it compares rows of its own formula column {column.header} with "
                            "this row's, which the code writes only for a typed column")
    return column_hive(column.header, "u")


def _paired_row_column(part: FormulaPart, place: Place) -> exp.Column:
    """This row's value a joined -IF(S) form compares with, as `k`: one of its typed columns."""
    column = None
    if isinstance(part, ThisRow) and is_own(part.table, place):
        column = column_named(place.query.table, part.column)
    if column is None or column.kind != TYPED:
        raise Refused("I1", "it compares rows with a value of this row that isn't one of its "
                            "typed columns, which the code doesn't write")
    return column_hive(column.header, "k")


def merged_ifs(part: Operation) -> Call | None:
    """Two or more -IFS forms added that differ in one value only, as one form matching any of
    those values (I2); else None."""
    calls = _added(part)
    if len(calls) < 2 or not all(isinstance(call, Call) for call in calls):
        return None
    first = calls[0]
    if first.name not in IFS_FORMS or any(call.name != first.name or len(call.args) != len(
            first.args) for call in calls):
        return None
    differing = [number for number in range(len(first.args))
                 if _is_differing_argument(calls, number)]
    if len(differing) != 1:
        return None
    values = tuple(call.args[differing[0]] for call in calls)
    if not all(isinstance(value, Constant) and isinstance(value.value, (str, int, float))
               and not re.match(r"[<>=]|.*[*?~]", str(value.value)) for value in values):
        return None
    args = list(first.args)
    args[differing[0]] = AnyOf(values)
    return Call(first.name, tuple(args))


def _is_differing_argument(calls: list[Call], number: int) -> bool:
    """Whether the calls' argument `number` differs between any two of them."""
    return len({call.args[number] for call in calls}) > 1


def _added(part: FormulaPart) -> list[FormulaPart]:
    if isinstance(part, Operation) and part.operator == "+":
        return _added(part.left) + _added(part.right)
    return [part]


def _ranked_form(part: FormulaPart, place: Place) -> IfsForm | None:
    """The -IFS form of a count that is a rank once 1 is added (I5): a COUNTIFS comparing a
    column with this row's, or a SUMPRODUCT that is one RANK() writes; None for any other."""
    if not isinstance(part, Call):
        return None
    if part.name == "COUNTIFS" and any(_this_row_compared(criteria) is not None
                                       for criteria in part.args[1::2]):
        return read_ifs(part)
    if part.name == "SUMPRODUCT":
        form = _sumproduct_form(part, place)
        if form is not None and _is_rank_form(form, place):
            return form
    return None


def _is_rank_form(form: IfsForm, place: Place) -> bool:
    """Whether a count over its own Table compares one column, ">" or "<", with this row's cell
    of it, and matches each other on this row's own."""
    comparisons = 0
    for header, criteria in form.pairs:
        compared = _this_row_compared(criteria)
        cell = criteria
        if compared is not None:
            comparisons += 1
            operator, cell = compared
            if operator not in ("<", ">"):
                return False
        if not _is_matched_cell(cell, header, place):
            return False
    return form.value is None and is_own(form.table, place) and comparisons == 1


def counted_rank_hive(form: IfsForm, place: Place) -> exp.Expression:
    """The rank a count plus 1 is, COUNTIFS(t[a], [@a], t[v], ">"&[@v])+1 or a SUMPRODUCT of
    the same conditions: `RANK() OVER (PARTITION BY a ORDER BY v DESC)`; with "<", ASC (I5)."""
    if not is_own(form.table, place):
        raise Refused("X1", "a COUNTIFS rank over another Table isn't a form the "
                            "Toolbox converts")
    partitions, order = [], None
    for header, criteria in form.pairs:
        compared = _this_row_compared(criteria)
        if compared is not None and order is None and compared[0] in (">", "<") and (
                compared[1] == ThisRow(compared[1].table, header)):
            order = window_order(this_row(header, place), compared[0] == ">")
        elif isinstance(criteria, ThisRow) and criteria.column.lower() == header.lower():
            partitions.append(this_row(header, place))
        else:
            raise Refused("X1", "a COUNTIFS rank with any other criteria isn't a form the "
                                "Toolbox converts")
    if order is None:
        raise Refused("X1", "a COUNTIFS rank compares one column with this row's")
    return exp.Window(this=rule_hive("RANK()"), partition_by=partitions or None,
                      order=exp.Order(expressions=[order]), over="OVER")


def window_order(expression: exp.Expression, descending: bool) -> exp.Ordered:
    """A window's ORDER BY on `expression`, as sqlglot reads `x` or `x DESC` in Hive."""
    if descending:
        return exp.Ordered(this=expression, desc=True, nulls_first=False)
    return exp.Ordered(this=expression, nulls_first=True)


def _rank_hive(call: Call, place: Place) -> exp.Expression:
    """RANK.EQ(x, t[x]) or RANK: `RANK() OVER (ORDER BY x DESC)`; with 1 as a third argument,
    ASC (F10)."""
    value, column = call_arguments(call, 2, 3)[:2]
    ascending = argument_given(call, 2) is not None and not is_number(call.args[2], 0)
    if not isinstance(column, WholeColumn) or not is_own(column.table, place) or not (
            isinstance(value, ThisRow) and value.column.lower() == column.column.lower()):
        raise Refused("X1", f"{call.name} ranks a row's value in its own Table's column")
    order = window_order(this_row(column.column, place), not ascending)
    return exp.Window(this=rule_hive("RANK()"), order=exp.Order(expressions=[order]),
                      over="OVER")


def _sumproduct_hive(call: Call, place: Place) -> exp.Expression:
    """SUMPRODUCT over conditions, its arguments multiplied: `*` is AND, `+` OR where both
    can't hold, or written `((..)+(..)>0)`; with a column to add `SUM(CASE WHEN .. THEN v ELSE
    0 END)`, with none `COUNT(CASE WHEN .. THEN 1 END)`; over its own Table `.. OVER ()`, over
    another a CROSS JOIN of its total; one comparing with this row's cell, its -IFS form (I3).
    Of whole columns alone, file 23's T1."""
    form = _sumproduct_form(call, place)
    if form is not None:
        return _form_hive(form, place)
    factors = _sumproduct_factors(call)
    table = _sumproduct_table(factors, place)
    rows = replace(place, row_table=table.name)
    conditions, values = [], []
    for factor in factors:
        if isinstance(factor, WholeColumn):
            values.append(hive_of(factor, rows))
        elif not is_number(factor, 1):
            conditions.append(_product_condition(factor, rows))
    if len(values) > 1 or not conditions:
        raise Refused("T1", "SUMPRODUCT of whole columns beside conditions, or of no "
                            "condition, isn't a form the Toolbox converts")
    if values:
        total = hive_call("SUM", [exp.Case().when(all_of(conditions), values[0]).else_(
            exp.Literal.number("0"))])
    else:
        total = hive_call("COUNT", [exp.Case().when(all_of(conditions),
                                                     exp.Literal.number("1"))])
    if is_own(table.name, place):
        return exp.Window(this=total, over="OVER")
    return totals_read(table, [], None, total, False, place)


def _sumproduct_factors(call: Call) -> list[FormulaPart]:
    """Each part a SUMPRODUCT multiplies, whether by `*` or as an argument of its own."""
    factors = []
    for product in call_arguments(call, 1, 255):
        factors += _multiplied(product)
    return factors


def _sumproduct_form(call: Call, place: Place) -> IfsForm | None:
    """A SUMPRODUCT whose conditions read this row's cells as the -IFS form that keeps the same
    rows, SUMPRODUCT((t[a]=[@a])*(t[v]>[@v])) as COUNTIFS(t[a], [@a], t[v], ">"&[@v]), so a
    whole column is never compared with itself; None where it reads none (I3)."""
    if not any(isinstance(part, ThisRow) for part in parts_of(call)):
        return None
    factors = _sumproduct_factors(call)
    table = _sumproduct_table(factors, place)
    values, pairs = [], []
    for factor in factors:
        if isinstance(factor, WholeColumn):
            values.append(factor.column)
        elif not is_number(factor, 1):
            pairs.append(_sumproduct_pair(factor, table, place))
    if len(values) > 1:
        raise Refused("T1", "SUMPRODUCT of whole columns beside conditions isn't a form the "
                            "Toolbox converts")
    if values:
        return IfsForm("SUM", table.name, values[0], pairs)
    return IfsForm("COUNT", table.name, None, pairs)


def _sumproduct_pair(factor: FormulaPart, table: Table,
                     place: Place) -> tuple[str, FormulaPart]:
    """One condition of a SUMPRODUCT that reads this row's cells, as an -IFS form's column and
    criteria: `t[v]>[@v]` as t[v], ">"&[@v]. Refused for any other shape, and where a blank,
    which Excel reads here as 0 or "" and Hive's compares skip, would change it."""
    unlisted = Refused("I3", "beside this row's cell, each SUMPRODUCT condition is one whole "
                             "column compared with a cell of this row, a number or a text; "
                             "try COUNTIFS or SUMIFS in the workbook")
    if not isinstance(factor, Operation) or factor.operator not in COMPARISONS:
        raise unlisted
    operator, whole, value = factor.operator, factor.left, factor.right
    if isinstance(value, WholeColumn):
        operator, whole, value = SWAPPED[operator], value, whole
    if not isinstance(whole, WholeColumn):
        raise unlisted
    column = column_named(table, whole.column)
    if column is None:
        raise Refused("X1", f"it reads {table.name}[{whole.column}], which {table.name} "
                            "doesn't have", Slip(table.name, whole.column))
    if isinstance(value, Constant) and _means_the_same_in_criteria(value.value):
        # I1's Hive keeps a blank for `<>` alone.
        if _can_be_blank(table, column, place) and (
                _keeps_a_blank(operator, value.value) != (operator == "<>")):
            raise Refused("I3", f"{table.name}[{column.header}] can be blank, which SUMPRODUCT "
                                "compares as 0 or an empty text and Hive doesn't; fill the "
                                "blanks, or use COUNTIFS or SUMIFS in the workbook, which "
                                "skip them")
        return column.header, Constant(operator + value_text(value.value))
    if not isinstance(value, ThisRow) or not is_own(value.table, place):
        raise unlisted
    if _can_be_blank(table, column, place) or kind_in(this_row(value.column, place),
                                                      place).blank:
        raise Refused("I3", f"{table.name}[{column.header}] or this row's {value.column} can "
                            "be blank, which SUMPRODUCT compares as 0 or an empty text and "
                            "Hive doesn't; fill the blanks, or use COUNTIFS or SUMIFS in the "
                            "workbook, which skip them")
    if operator == "=":
        return column.header, value
    return column.header, Operation("&", Constant(operator), value)


def _means_the_same_in_criteria(value: object) -> bool:
    """Whether a value means the same after `=` as in an -IFS criteria: a number, or a text
    that is no number, holds no wildcard and starts with no comparison."""
    if isinstance(value, str):
        has_no_sign = re.fullmatch(r"[^<>=*?~][^*?~]*", value) is not None
        return has_no_sign and _criteria_literal(value).is_string
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _keeps_a_blank(operator: str, value: str | float) -> bool:
    """Whether a blank cell, compared with a value in Excel, holds: it is 0 beside a number,
    and beside a text an empty one, below every other as 0 is below 1."""
    number = 1 if isinstance(value, str) else value
    return {"=": number == 0, "<>": number != 0, "<": 0 < number, ">": 0 > number,
            "<=": 0 <= number, ">=": 0 >= number}[operator]


def _can_be_blank(table: Table, column: Column, place: Place) -> bool:
    """Whether a row of a Table, the formula's own or another, can be blank in a column, or
    hold ""."""
    kind = whole_column_kind(table, column, place)
    return kind.blank or kind.empty


def whole_column_kind(table: Table, column: Column, place: Place) -> ColumnKind:
    """What a column of a Table, the formula's own or another, holds."""
    if is_own(table.name, place):
        return kind_in(this_row(column.header, place), place)
    return table_kinds(table, place.query.book).get(hive_name(column.header), ColumnKind())


def _sumproduct_table(factors: list[FormulaPart], place: Place) -> Table:
    """The one Table whose whole columns a SUMPRODUCT reads, which has Hive."""
    tables = set()
    for factor in factors:
        tables |= {part.table.lower() for part in parts_of(factor)
                   if isinstance(part, WholeColumn)}
    if len(tables) != 1:
        raise Refused("X1", "SUMPRODUCT reads whole columns of one Table")
    table = table_named(tables.pop(), place)
    if not is_own(table.name, place) and (
            Piece(EXCEL_TABLE, table.name) not in place.query.book.reads):
        raise Refused("X1", f"it reads {table.name}, which has no Hive")
    return table


def _multiplied(part: FormulaPart) -> list[FormulaPart]:
    if isinstance(part, Operation) and part.operator == "*":
        return _multiplied(part.left) + _multiplied(part.right)
    return [part]


def _product_condition(factor: FormulaPart, place: Place) -> exp.Expression:
    """One condition of a SUMPRODUCT: a comparison of a column, or two added, which is OR
    written `((..)+(..)>0)`, or where they can't both hold (I3)."""
    if isinstance(factor, Operation) and factor.operator == ">" and is_number(factor.right, 0):
        sides = _added(factor.left)
    elif isinstance(factor, Operation) and factor.operator == "+":
        sides = _added(factor)
        if not _is_exclusive(sides):
            raise Refused("X1", "SUMPRODUCT adds conditions that can both hold; write it "
                                "((..)+(..)>0)")
    else:
        if not isinstance(factor, Operation) or factor.operator not in COMPARISONS:
            raise Refused("X1", "a SUMPRODUCT factor is a condition, a column or 1")
        return hive_of(factor, place)
    joined = hive_of(sides[0], place)
    for side in sides[1:]:
        joined = binary(exp.Or, joined, hive_of(side, place))
    return exp.Paren(this=joined)


def _is_exclusive(sides: list[FormulaPart]) -> bool:
    """Whether conditions can't both hold: each `t[s] = "x"` on one column, with another
    value."""
    if not all(isinstance(side, Operation) and side.operator == "=" and isinstance(
            side.left, WholeColumn) and isinstance(side.right, Constant) for side in sides):
        return False
    return len({side.left for side in sides}) == 1 and len(
        {side.right for side in sides}) == len(sides)


# Each function file 11 lists, by its name, and the function that writes its Hive.
FUNCTIONS: dict[str, Callable[[Call, Place], exp.Expression]] = {
    **dict.fromkeys(SAME_IN_HIVE, _same_in_hive),
    "AND": _and_hive, "OR": _or_hive, "NOT": _not_hive, "IF": _if_hive, "IFS": _ifs_case_hive,
    "SWITCH": _switch_hive, "ISBLANK": _isblank_hive, "MIN": _least_or_greatest,
    "MAX": _least_or_greatest, "LEFT": _left_or_right, "RIGHT": _left_or_right,
    "TRIM": _trim_hive, "MID": _mid_hive, "FIND": _find_hive, "SEARCH": _find_hive,
    "ISNUMBER": _isnumber_hive,
    "CONCATENATE": _concat_hive, "CONCAT": _concat_hive, "TEXTJOIN": _textjoin_hive,
    "VALUE": _value_hive, "YEAR": _date_part_hive, "MONTH": _date_part_hive,
    "DAY": _date_part_hive, "DATE": _date_hive, "TODAY": _today_hive,
    "DATEDIF": _datedif_hive, "EOMONTH": _eomonth_hive, "EDATE": _edate_hive,
    "WEEKDAY": _weekday_hive, "TEXT": _text_hive, "XLOOKUP": _xlookup_hive,
    "VLOOKUP": _vlookup_hive, "INDEX": _index_hive, "RANK": _rank_hive,
    "RANK.EQ": _rank_hive, "SUMPRODUCT": _sumproduct_hive,
    **dict.fromkeys(IFS_FORMS, _ifs_form_hive),
}


def summary_matches(table: Table) -> set[str]:
    """Each column of `table`, in lower case, that an -IF(S) form of its formulas over another
    Table, or a GETPIVOTDATA, matches on with this row's value (file 15's P4 and R1)."""
    found: set[str] = set()
    for column in table.columns:
        formulas = [cell for cell in column.cells if is_formula(cell)]
        if column.kind == TYPED or not formulas:
            continue
        try:
            parts = list(parts_of(read_formula(formulas[0])))
        except Refused:
            continue
        for part in parts:
            if isinstance(part, Call) and part.name in IFS_FORMS:
                found |= _matched_on(part, table)
            elif isinstance(part, Call) and part.name == "GETPIVOTDATA":
                found |= _items_matched_on(part, table)
    return found


def _items_matched_on(call: Call, table: Table) -> set[str]:
    """The columns of `table` a GETPIVOTDATA names its items by, this row's value of each,
    `"team", [@team]`: each pair after its value and its cell."""
    return {item.column.lower() for item in call.args[3::2]
            if isinstance(item, ThisRow) and item.table.lower() in ("", table.name.lower())}


def _matched_on(call: Call, table: Table) -> set[str]:
    try:
        form = read_ifs(call)
    except Refused:
        return set()
    if not form.table or form.table.lower() == table.name.lower():
        return set()
    return {criteria.column.lower() for _, criteria in form.pairs
            if isinstance(criteria, ThisRow) and criteria.table.lower() in (
                "", table.name.lower())}
