"""What the Toolbox answers SQL Builder (toolbox-9-build tickets 58, 64, 67 and 68; ADR 0019).

SQL Builder works out neither the Hive nor the rows itself: `answer` is the one call it makes
for them. It takes the workbook SQL Builder would save and gives, as JSON, the Hive of each
table it makes and of each shape drawn, with the rows that Hive gives, run on the pasted rows as
the Workbook check runs it (`check.py`). A value that can't be worked out is ?, with why, never
a guess. Asked with `open`, it gives a workbook's steps instead, for SQL Builder to draw:
`_drawing_of` reads them from what `reader.py` and `m_reader.py` read, and refuses a workbook
its shapes can't hold.

A drawing is one or more lines of shapes, each named: a line's last query has its name, and
another line may read it (`_lines_of`). The shapes answered for are those of the line saved.
A shape's Hive is the conversion's own, of the workbook cut off after that shape
(`_cut_off_after`), so nothing here writes Hive but the conversion. Two things are done to its
trees: each source gets the database and table name you typed, and a `LIMIT 100` goes under the
copy to explore with.
"""

from __future__ import annotations

import datetime
import decimal
import difflib
import json
import math
import re
import zipfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace

import sqlglot
from sqlglot import exp

from ..core.shared import in_words
from ..core.trees import simple_name
from ..core.writing import sql_text, typed_hive
from .check import column_types, hive_value, NotRun, query_of, run_over_the_workbook
from .formula_reader import (
    Call,
    Constant,
    FormulaPart,
    Operation,
    Refused,
    ThisRow,
    WholeColumn,
    read_formula,
)
from .formulas import (
    COMPARISONS,
    KEYS,
    LINES_LABEL,
    MARK,
    PARAMETERS,
    PLAIN_NAME,
    REFUSED,
    SAVED_LINE_LABEL,
    IfsForm,
    Note,
    read_ifs,
    tables_of,
    window_order,
)
from .hive import DATABASE, WorkbookHive, workbook_hive
from .m_reader import (
    MCall,
    MEach,
    MField,
    MItem,
    MLet,
    MList,
    MName,
    MNegative,
    MOperation,
    MPart,
    MRecord,
    MType,
    MValue,
    read_m,
)
from .pivot_hive import FROM_BASE_ITEM
from .power_query import AS_WRITTEN, JOIN_KINDS, LIST_AGGREGATES
from .reader import (
    EXCEL_TABLE,
    POWER_QUERY,
    TYPED,
    VALUE_FILTER,
    Column,
    LoopError,
    Piece,
    Query,
    Table,
    Workbook,
    coordinate,
    is_formula,
    read_workbook,
)
from .totals import TOTAL_ROW

# A Filter's tests of one column alone, as SQL Builder names each, with its operator
# beside null.
BLANK_TESTS = {"is blank": "=", "is not blank": "<>"}
# Whether a Filter keeps the rows all of its conditions are true for, or any, as M joins them.
MATCHES = {"all": "and", "any": "or"}
# A Group's two totals that aren't an aggregate of a column's values, as SQL Builder names them.
COUNT_ROWS = "Count rows"
COUNT_DIFFERENT = "Count different values"
# What a Compare with its group works out, as SQL Builder names each.
RUNNING_TOTAL = "running total"
RANK = "rank"
ROW_NUMBER = "row number"
GROUP_TOTAL = "group's total"
# The two ways a group's rows are ordered: M's name for each, and the comparison an -IFS formula
# finds the rows so far by, or the rows ahead of this one.
ORDERS = {"descending": "Order.Descending", "ascending": "Order.Ascending"}
ROWS_SO_FAR = {"descending": ">=", "ascending": "<="}
ROWS_AHEAD = {"descending": ">", "ascending": "<"}
# What a piece of Hive kept as written is, in a drawing: one column's expression, a condition
# the rows are kept by, or a whole query over the rows before.
WRITTEN_COLUMN, WRITTEN_FILTER, WRITTEN_QUERY = "column", "filter", "query"
# How a value SQL Builder can't work out is shown.
UNKNOWN = "?"
# How many rows the copy to explore with gives.
ROWS_TO_EXPLORE = 100
# The name a Power Query gives, after its last `in`.
RESULT_NAME = re.compile(r'(#"(?:[^"]|"")*"|[\w.]+)\s*;?\s*$')
# A formula as an Excel file holds it, piece by piece: text in quotes, the prefix of a newer
# function, a column of the same row of a Table, and the short form of one.
STORED_FORMULA = re.compile(
    r'"(?:[^"]|"")*"|(?:_xlfn\.|_xlws\.)+(?=\w+\()'
    r"|(\w*)\[\[#This Row\],\[([^\]]+)\]\]|(\w+)\[@", re.IGNORECASE)
# The conversion's reason for a function of Excel's it hasn't got, such as ROUNDX.
UNKNOWN_FUNCTION = re.compile(r"(\S+) is a formula the Toolbox doesn't convert")
# What the conversion's reasons say, and what SQL Builder says in its place, in this order.
SAID_BY_SQL_BUILDER = (
    ("a Hive table", "a table"), ("no Hive", "no SQL"), ("Hive", "the SQL"),
    ("the Toolbox doesn't convert", "SQL Builder can't use"),
    ("the Toolbox converts", "SQL Builder can use"), ("the Toolbox", "SQL Builder"),
    (": a Decision of its table", ": the SQL has it"), (", a Decision of its table", ""))
# What Excel calls each Total Row's SUBTOTAL, by its number.
TOTAL_ROW_FUNCTIONS = {"101": "average", "102": "countNums", "103": "count", "104": "max",
                       "105": "min", "107": "stdDev", "109": "sum", "110": "var"}


def answer(workbook: bytes, asked: str) -> str:
    """The Toolbox's answer to SQL Builder, as JSON, of the .xlsx file `workbook`.

    `asked` is JSON too: {"database": the database every table starts with, "names": {a pasted
    table: {"database", "table"}}}, or {"open": true}, for the steps to draw. The first gives
    `problem`, why the file couldn't be read, or ""; `refused`, what the converter refused;
    `tables`, each source's columns with their Hive types; `shapes`, a result for each shape
    of the line saved, with `tied`, what to do where rows it numbers tie; and `finals`, a result
    for each table the workbook makes, as `_result` gives one.
    The second gives `problem` and `drawing`."""
    request = json.loads(asked)
    problem, book = "", None
    try:
        book = read_workbook(bytes(workbook))
    except LoopError as error:
        problem = f"{error.what} Usual fix: {error.fix}"
    except (zipfile.BadZipFile, KeyError, SyntaxError, ValueError):
        problem = "The file can't be read. Choose a workbook saved in Excel as .xlsx."
    if request.get("open"):
        return json.dumps(_opened(book, problem))
    if book is None:
        return json.dumps({"problem": problem, "refused": [], "tables": {}, "shapes": [],
                           "finals": {}})
    names = _Names(request.get("database", ""), request.get("names", {}))
    hive = workbook_hive(book, database=names.database or DATABASE)
    return json.dumps({
        "problem": "",
        "refused": [_refusal_text(note, book) for note in hive.notes if note.kind == REFUSED],
        "tables": {table.name: _typed_columns(table) for table in tables_of(book).values()
                   if not table.loaded_by},
        "shapes": _shape_results(book, names),
        "finals": {name: _result(name, hive, book, names)
                   | {"said": _said_of(name, hive, book),
                      "why_sql_alone": _why_sql_alone(name, book)} for name in hive.finals}})


def sql_of_final(workbook: bytes, final: str, database: str) -> tuple[str, list[str]]:
    """The Hive of one table of a workbook SQL Builder wrote, "" where it has none, and what is
    refused of it: `answer`'s own, with no row worked out."""
    book = read_workbook(workbook)
    hive = workbook_hive(book, database=database)
    read = _pieces_read(final, book)
    refused = [_refusal_text(note, book) for note in hive.notes
               if note.kind == REFUSED and _place_of(note) in read]
    return sql_text(hive.finals[final]) if final in hive.finals else "", refused


def _typed_columns(table: Table) -> list[list[str]]:
    """Each typed column of a Table, with its Hive type."""
    typed = replace(table, columns=[column for column in table.columns
                                    if column.kind == TYPED])
    return [[column.header, kind] for column, kind in
            zip(typed.columns, column_types(typed).values())]


def _shape_results(book: Workbook, names: _Names) -> list[dict[str, object]]:
    """A result for each shape of the line saved, as things stand after it; none for a workbook
    SQL Builder can't draw."""
    try:
        drawing = _drawing_of(book)
    except _CantDraw:
        return []
    results = []
    for number in range(len(drawing.saved_line.shapes)):
        cut_off, final = _cut_off_after(book, drawing, number)
        hive = workbook_hive(cut_off, database=names.database or DATABASE)
        results.append(_result(final, hive, cut_off, names)
                       | {"tied": _tied_text(book, drawing, number)})
    return results


def _tied_text(book: Workbook, drawing: _Drawing, number: int) -> str:
    """What to do where rows of one group tie, on the rows pasted, in the order shape `number`
    numbers them by, so that Hive may number either first; "" where none do, where the shape
    numbers no row, or where it can't be told."""
    shape = drawing.saved_line.shapes[number]
    if not shape.query or shape.kind not in ("keep", "compare"):
        return ""
    cut_off, final = _cut_off_after(book, drawing, number, shape.source)
    before = workbook_hive(cut_off).finals.get(final)
    if before is None:
        return ""
    keys = [exp.column(key, quoted=True) for key in shape.answers["keys"]]
    order = [exp.column(each["column"], quoted=True) for each in shape.answers["order"]]
    ranked = exp.Window(
        this=exp.Rank(), partition_by=[key.copy() for key in keys], over="OVER",
        order=exp.Order(expressions=[
            window_order(column.copy(), each["direction"] == "descending")
            for column, each in zip(order, shape.answers["order"])]))
    alike = exp.Window(this=exp.Count(this=exp.Star()), partition_by=[*keys, *order],
                       over="OVER")
    asked = exp.select(exp.alias_(ranked, "place"), exp.alias_(alike, "alike")).from_(
        _with_simple_names(before).subquery("rows_before"))
    try:
        places = run_over_the_workbook(asked, cut_off, DATABASE).rows
    except NotRun:
        return ""
    listed = in_words([each["column"] for each in shape.answers["order"]])
    settle = "To settle it, add another column to order by, such as an ID."
    count = int(shape.answers.get("count", 0))
    tied = f"In the rows you gave, some rows of one group tie on {listed}"
    if any(place <= count < place + rows - 1 for place, rows in places):
        return f"{tied}, and not all of them can be kept: the SQL may keep either. {settle}"
    is_shown = shape.kind == "compare" or shape.answers["number"]["keeps"]
    if is_shown and any(rows > 1 and (not count or place <= count) for place, rows in places):
        return f"{tied}: the SQL may number either first. {settle}"
    return ""


# --- One table's result ----------------------------------------------------------------------


def _result(final: str, hive: WorkbookHive, book: Workbook, names: _Names
            ) -> dict[str, object]:
    """What SQL Builder shows of one table: its `columns`, a [name, Hive type] each; its `rows`;
    `unknown`, why some values are ?, and `unknown_columns`, the columns they are in;
    `refused`; its `hive_text`; `queries`, the name of each query of its WITH; `to_put_right`,
    each name the Hive still needs before it can run; `without_database`, each table it names
    alone, as no database was given; and `copy` and `limited`, that Hive ready
    to run, the second with a LIMIT, with a comment line on top for each of those and each
    refusal. A table with no Hive has its refusals alone."""
    read = _pieces_read(final, book)
    refused = [_refusal_text(note, book) for note in hive.notes
               if note.kind == REFUSED and _place_of(note) in read]
    if final not in hive.finals:
        return {"columns": [], "rows": [], "unknown": "", "unknown_columns": [],
                "refused": refused, "hive_text": "", "queries": [], "to_put_right": [],
                "without_database": [], "copy": "", "limited": ""}
    tree = hive.finals[final].copy()
    worked_out = _worked_out(tree, book)
    refused_names, without_database = names.write_into(tree)
    to_put_right = refused_names + _columns_to_fill_in(tree)
    comments = [f"-- {line}" for line in [*to_put_right, *refused]]
    text = sql_text(tree, pretty=True)
    limited = text
    if tree.args.get("limit") is None:
        limited = f"{text}\nLIMIT {ROWS_TO_EXPLORE}"
    return {"columns": worked_out.columns, "rows": worked_out.rows,
            "unknown": worked_out.why_unknown, "unknown_columns": worked_out.unknown,
            "refused": refused, "hive_text": text,
            "queries": [cte.alias for cte in tree.ctes], "to_put_right": to_put_right,
            "without_database": without_database,
            "copy": "\n".join([*comments, text]),
            "limited": "\n".join([*comments, limited])}


def _said_of(final: str, hive: WorkbookHive, book: Workbook) -> list[str]:
    """What the conversion refused, or marks, of a final and what it reads, a line each: said
    of a workbook no shape drew."""
    read = _pieces_read(final, book)
    return list(dict.fromkeys(
        f"{note.where}: {_reason_as_sql_builder_says_it(' '.join(note.text.split()))}"
        for note in hive.notes if note.kind in (REFUSED, MARK) and _place_of(note) in read))


def _why_sql_alone(final: str, book: Workbook) -> str:
    """Why a PivotTable is shown as its SQL alone, and not drawn, or "": no shape says bins, an
    item worked out from others, a Top 10 or a base item (toolbox-9-build ticket 69)."""
    for pivot in book.pivot_tables:
        if pivot.name != final:
            continue
        fields = [pivot.fields[name] for name in [*pivot.rows, *pivot.columns]
                  if name in pivot.fields]
        if any(each.calculated_items for each in fields):
            return "it has a calculated item, and no step works an item out from others"
        if any(each.grouping is not None and each.grouping.by in ("Number", "Items")
               for each in fields):
            return "it groups values into bins, and no step does"
        if any(each.kind == VALUE_FILTER for each in pivot.filters):
            return ("it keeps the items whose totals pass a filter, as a Top 10 does, and no "
                    "step does")
        if any(value.shown_as in FROM_BASE_ITEM for value in pivot.values):
            return "it compares each value with a base item's, and no step does"
    return ""


def _pieces_read(final: str, book: Workbook) -> set[str]:
    """The place, as a Note names it, of a final and of each piece it reads, at any depth."""
    places = {final}
    waiting = [piece for piece in book.order
               if piece.kind != POWER_QUERY and piece.name == final.removesuffix(TOTAL_ROW)]
    seen: set[Piece] = set()
    while waiting:
        piece = waiting.pop()
        if piece in seen:
            continue
        seen.add(piece)
        named = piece.name
        if piece.kind == POWER_QUERY:
            named = f'Power Query "{piece.name}"'
        places.add(named)
        waiting += book.order.get(piece, [])
    return places


def _place_of(note: Note) -> str:
    """The piece a Note is about: `runs` for one at `runs[hours]`."""
    return note.where.partition("[")[0]


def _refusal_text(note: Note, book: Workbook) -> str:
    """A refusal in plain words, on one line: what isn't converted, why, and what to change. A
    column no table has is said to be that, with the nearest name, as it is most often a slip
    of the keyboard; and of a column typed with no brackets, how to write it is enough."""
    table, _, column = note.where.rstrip("]").partition("[")
    why = " ".join((note.why or note.text).split())
    if not column:
        return (f"SQL Builder can't use {table}: {_reason_as_sql_builder_says_it(why)}. Change "
                "the step that writes it, or take it out.")
    if note.slip is not None and note.slip.table:
        read = note.slip
        headers = [each.header for each in tables_of(book)[read.table.lower()].columns
                   if (read.table.lower(), each.header) != (table.lower(), column)]
        return (f"There is no column {read.column} in {read.table}, so {column} is NULL. "
                f"{_nearest_text(read.column, headers)} Choose its step to change the "
                "formula.")
    if note.slip is not None:
        return (f"Write a column of the same row in brackets, as [@{note.slip.column}], in the "
                f"formula of {column}.")
    refused = f"SQL Builder can't use the formula of {column}, so {column} is NULL: "
    reason = _reason_as_sql_builder_says_it(why)
    unknown = UNKNOWN_FUNCTION.fullmatch(why)
    if unknown is not None:
        refused, reason = f"SQL Builder can't use {unknown[1]}, so {column} is NULL", ""
    return (f"{refused}{reason}. Choose its step to change the formula, and to see the "
            "functions it may use.")


def _reason_as_sql_builder_says_it(why: str) -> str:
    """A refusal's reason as SQL Builder says it: the SQL, where the conversion says Hive, and
    SQL Builder, where it says the Toolbox, which the person may not have."""
    for conversions, own in SAID_BY_SQL_BUILDER:
        why = why.replace(conversions, own)
    return why


def _nearest_text(typed: str, headers: list[str]) -> str:
    """Which of a table's columns `typed` may stand for, or all of them where none is near."""
    by_lower = {header.lower(): header for header in headers}
    near = difflib.get_close_matches(typed.lower(), by_lower, n=1)
    if near:
        return f"Did you mean {by_lower[near[0]]}?"
    return f"Its columns are {in_words(headers)}."


def _columns_to_fill_in(tree: exp.Query) -> list[str]:
    """A line naming each column the Hive holds in <...>, as its header isn't a plain name."""
    columns = [each.name for each in tree.find_all(exp.Column) if each.name.startswith("<")]
    if not columns:
        return []
    listed = in_words(list(dict.fromkeys(columns)))
    return [f"Before you use the SQL, write each column's real name in place of {listed}."]


# --- The real database and name of each source -----------------------------------------------


@dataclass
class _Names:
    """What you typed for the tables: `database`, where each one is unless its own is given,
    "" where none was given or it isn't a name Hive reads; and `tables`, each pasted table's
    own {"database", "table"}. A name Hive doesn't read is never written into the Hive, nor
    said back."""

    database: str
    tables: dict[str, dict[str, str]]
    is_refused: bool = False  # Hive reads no such name as the database typed

    def __post_init__(self) -> None:
        self.database = self.database.strip()
        self.is_refused = self.database != "" and not simple_name(self.database)
        if self.is_refused:
            self.database = ""
        self.tables = {name.lower(): given for name, given in self.tables.items()}

    def write_into(self, tree: exp.Query) -> tuple[list[str], list[str]]:
        """Write each source's database and name into the Hive, and give back a line for each
        name typed that Hive can't read, and the name of each table written alone, as no
        database was given for it."""
        without_database: list[str] = []
        refused: list[str] = []
        tables = list(tree.find_all(exp.Table))
        steps_read = [table for table in tables if not table.db]  # each by its CTE's name
        sources = [table for table in tables if table.db]
        for source in sources:
            pasted = source.name
            given = self.tables.get(pasted.lower(), {})
            database = given.get("database", "").strip()
            if database and not simple_name(database):
                refused.append(f"another database for {pasted}")
                source.set("db", exp.Identifier(this=DATABASE, quoted=False))
            elif database:
                source.set("db", exp.Identifier(this=database, quoted=False))
            elif not self.database:
                without_database.append(pasted)
                if not self.is_refused:
                    source.set("db", None)
            table = given.get("table", "").strip()
            if table and not simple_name(table):
                refused.append(f"another table name for {pasted}")
                to_fill_in = f"<{pasted}>"  # a blank for the person, as <database> is
                source.set("this", exp.Identifier(this=to_fill_in, quoted=False))
            elif table:
                source.set("this", exp.Identifier(this=table, quoted=False))
        without_database = list(dict.fromkeys(without_database))
        lines = self._lines(without_database, list(dict.fromkeys(refused)))
        if self.is_refused:
            return lines, []
        alone = [source.name for source in sources if not source.db]
        rename_steps_named_as(alone, tree, steps_read)
        return lines, list(dict.fromkeys(alone))

    def _lines(self, without_database: list[str], refused: list[str]) -> list[str]:
        lines = []
        rule = ("use letters, digits and _, starting with a letter or _, and not a word of "
                "SQL's own, such as select")
        if without_database and self.is_refused:
            lines.append(f"Before you use the SQL, type another database for "
                         f"{in_words(without_database)}: {rule}.")
        if refused:
            lines.append(f"Before you use the SQL, type {in_words(refused)}: {rule}.")
        return lines


def rename_steps_named_as(tables: list[str], tree: exp.Query, steps_read: list[exp.Table]
                           ) -> None:
    """Number each CTE that has the name of a table written with no database: Hive would read
    the CTE for the table. What reads the CTE keeps calling it by the name it had."""
    taken = {name.lower() for name in tables}
    names = taken | {cte.alias.lower() for cte in tree.ctes}
    for cte in tree.ctes:
        name = cte.alias
        if name.lower() not in taken:
            continue
        number = 2
        while f"{name}_{number}".lower() in names:
            number += 1
        renamed = f"{name}_{number}"
        names.add(renamed.lower())
        cte.args["alias"].set("this", exp.to_identifier(renamed))
        for read in steps_read:
            if read.name.lower() == name.lower():
                called = read.alias or read.name
                read.set("this", exp.to_identifier(renamed))
                read.set("alias", exp.TableAlias(this=exp.to_identifier(called)))


# --- The rows a table's Hive gives, on the pasted rows ---------------------------------------


@dataclass
class _WorkedOut:
    """The rows a Hive query gives on the pasted rows: each column with its Hive type; the
    rows, `UNKNOWN` in each column of `unknown`; and why those can't be worked out."""

    columns: list[list[str]]
    rows: list[list[object]]
    unknown: list[str] = field(default_factory=list)
    why_unknown: str = ""


def _worked_out(tree: exp.Query, book: Workbook) -> _WorkedOut:
    """A query's columns and rows, run as the Workbook check runs it. Where that stops, each
    column that stops it is unknown, and the others are worked out without it; where no row
    can be told, one row of ? stands for them."""
    query = _with_simple_names(tree)
    names = query.named_selects

    def rows_of(columns: list[str]) -> list[tuple[object, ...]]:
        if columns == names:
            return run_over_the_workbook(query, book, "ops").rows
        asked = exp.select(*columns).from_(query.subquery("worked_out"))
        try:
            return run_over_the_workbook(asked, book, "ops").rows
        except NotRun:
            return run_over_the_workbook(_with_known_functions(asked), book, "ops").rows

    reasons = _columns_that_stop(rows_of, names)
    unknown = list(reasons)
    known = [name for name in names if name not in unknown]
    rows = [[UNKNOWN] * len(names)]
    if known:
        rows = [_row_shown(dict(zip(known, given)), names) for given in rows_of(known)]
    types = _types_of(query, book, rows)
    columns = [[name, kind] for name, kind in zip(tree.named_selects, types)]
    why = ""
    if unknown:
        why = (f"? is a value SQL Builder can't work out, in {in_words(unknown)}: "
               f"{reasons[unknown[0]]}. Run the SQL to see it.")
    return _WorkedOut(columns, rows, unknown, why)


def _row_shown(values: dict[str, object], names: list[str]) -> list[object]:
    """A row as SQL Builder shows it, UNKNOWN in each of its columns `values` doesn't hold."""
    return [_json_value(values.get(name, UNKNOWN)) for name in names]


def _with_known_functions(query: exp.Query) -> exp.Query:
    """The query with each function sqlglot doesn't know, such as PMOD, written as one it knows
    and can't run. sqlglot runs a column nothing reads only where it holds an unknown function,
    in case that gives rows of its own; so a query that runs like this reads none of them."""
    changed = query.copy()
    for function in list(changed.find_all(exp.Anonymous)):
        function.replace(exp.Initcap(this=exp.Literal.string("")))
    return changed


def _with_simple_names(tree: exp.Query) -> exp.Query:
    """The query as the check reads its Hive, each `<...>` still to fill in named as the
    pasted rows name it."""
    named = tree.copy()
    for part in named.find_all(exp.Identifier):
        part.set("this", str(part.this).removeprefix("<").removesuffix(">"))
    return query_of(sql_text(named))


def _columns_that_stop(rows_of: Callable[[list[str]], list[tuple[object, ...]]],
                       columns: list[str]) -> dict[str, str]:
    """Which of `columns` stop the query, found by halves, each with why."""
    try:
        rows_of(columns)
    except NotRun as why:
        if len(columns) == 1:
            return {columns[0]: _reason_text(why)}
        half = len(columns) // 2
        return (_columns_that_stop(rows_of, columns[:half])
                | _columns_that_stop(rows_of, columns[half:]))
    return {}


def _reason_text(why: NotRun) -> str:
    """Why the check couldn't run a query, as SQL Builder says it: the function it hasn't got,
    and never the words of a Python error."""
    if why.missing_part:
        return f"it can't run {why.missing_part}, which the SQL uses"
    return "SQL Builder can't run this SQL on the rows you gave"


def _json_value(value: object) -> object:
    """A value the executor gave, as JSON holds it: a day as its text, and so a number JSON has
    none for, as Hive writes it: NaN, Infinity or -Infinity."""
    if isinstance(value, decimal.Decimal):
        value = float(value)
    if isinstance(value, float) and math.isnan(value):
        return "NaN"
    if isinstance(value, float) and math.isinf(value):
        return "Infinity" if value > 0 else "-Infinity"
    if isinstance(value, (datetime.date, datetime.datetime)):
        return str(value)
    return value


def _types_of(query: exp.Query, book: Workbook, rows: list[list[object]]) -> list[str]:
    """Each column's Hive type, worked out by sqlglot from the sources' columns, or, where it
    can't tell, from the column's rows; "" where neither tells."""
    schema: dict[str, dict[str, dict[str, str]]] = {}
    tables = tables_of(book)
    for source in query.find_all(exp.Table):
        if source.db and source.name.lower() in tables:
            schema.setdefault(source.db, {})[source.name] = column_types(
                tables[source.name.lower()])
    names = query.named_selects
    found: list[str] = [""] * len(names)
    try:
        typed = typed_hive(query.copy(), schema)
        found = [_type_text(select) for select in typed.selects]
    except sqlglot.errors.SqlglotError:
        pass  # the rows tell what they can
    for at, kind in enumerate(found):
        values = [row[at] for row in rows]
        if not kind and any(value is not None for value in values) and UNKNOWN not in values:
            column = Column(names[at], TYPED, values, stored=values)
            [found[at]] = column_types(Table("", "", [column])).values()
    return found


def _type_text(select: exp.Expression) -> str:
    """The Hive type sqlglot gave a column, such as "bigint", or "" for none."""
    if select.type is None or select.is_type("unknown", "null"):
        return ""
    return sql_text(select.type).lower()


# --- A workbook cut off after one shape ------------------------------------------------------


def _cut_off_after(book: Workbook, drawing: _Drawing, number: int, step: str = ""
                   ) -> tuple[Workbook, str]:
    """The workbook as it stood after shape `number` of the line saved, and the table that shape
    gives: the queries and formula columns after it left out, with each line this one doesn't
    read, and its own query ending at its step, or at `step`, an earlier one of that query."""
    drawn = drawing.saved_line.shapes[:number + 1]
    last = drawn[-1]
    behind = drawing.lines_behind(drawing.result)
    shapes_left = [*drawn]
    for line in behind:
        shapes_left += line.shapes
    formulas = {(shape.table, shape.answers["name"]) for shape in shapes_left
                if not shape.query}
    loaded_by = {table.name: table.loaded_by for table in tables_of(book).values()}
    # A Table of the New columns drawn holds a query's rows, or typed ones: loaded by "".
    queries_drawn = {shape.query or loaded_by[shape.table] for shape in drawn} - {""}
    for line in behind:
        queries_drawn.update(line.queries)
    queries = {query.name: replace(query) for query in book.queries
               if query.name in queries_drawn}
    pieces_left = {Piece(POWER_QUERY, name) for name in queries}
    sheets = []
    for sheet in book.sheets:
        tables = []
        for table in sheet.tables:
            # The Table of the shape's own query holds what comes after its last step.
            if table.loaded_by and (table.loaded_by not in queries_drawn
                                    or table.loaded_by == last.query):
                continue
            columns = [column for column in table.columns if column.kind == TYPED
                       or (table.name, column.header) in formulas]
            tables.append(replace(table, columns=columns, has_total_row=False))
            pieces_left.add(Piece(EXCEL_TABLE, table.name))
        sheets.append(replace(sheet, tables=tables))
    order = {}
    for piece, read in book.order.items():
        if piece in pieces_left:
            order[piece] = [each for each in read if each in pieces_left]
    if last.query:
        own = queries[last.query]
        own.m = _ending_at(own.m, step or last.step)
        own.loads = last.query
        sheets[0].tables.append(Table(last.query, "", [], loaded_by=last.query))
        order[Piece(EXCEL_TABLE, last.query)] = [Piece(POWER_QUERY, last.query)]
    left = Workbook(sheets, book.defined_names, list(queries.values()), order)
    return left, last.query or last.table


def _ending_at(m: str, step: str) -> str:
    """A query's M, giving its step `step` in place of its last."""
    named = step
    if not re.fullmatch(r"[A-Za-z_]\w*", step):
        named = '#"' + step.replace('"', '""') + '"'
    return m[:RESULT_NAME.search(m).start()] + named


# --- A workbook as SQL Builder's shapes ------------------------------------------------------


class _CantDraw(Exception):
    """Why SQL Builder's shapes can't hold a workbook, with what to do about it."""


class _NotAStep(Exception):
    """A step of a Power Query that isn't one of SQL Builder's."""


@dataclass
class _Shape:
    """One shape: its kind and its answers, as sql_builder/steps.py's STEPS names them; for one
    that is a formula column, the Table it is on and each row, from 0, with a value typed over
    its formula; for any other, its query and its step's name there, the step or query whose
    rows it reads (`source`), whether it is that query's first or last, and the query it reads
    straight, before the formulas on that query's Table, if any. `gives` is what a step that
    numbers rows lists as its columns, in order."""

    kind: str
    answers: dict[str, object]
    table: str = ""
    typed_over: list[tuple[int, object]] = field(default_factory=list)
    query: str = ""
    step: str = ""
    source: str = ""
    is_first: bool = False
    is_last: bool = False
    reads_query: str = ""
    loads_no_table: bool = False
    gives: list[str] = field(default_factory=list)


@dataclass
class _Line:
    """One line of a drawing: its name, the Table or the other line it starts from, its shapes
    in order, its queries and each other line it reads, by name."""

    name: str
    start: str
    shapes: list[_Shape]
    queries: list[str] = field(default_factory=list)
    lines_read: list[str] = field(default_factory=list)


@dataclass
class _QueryDrawn:
    """One Power Query: its name; the Table its first step reads, or the other query it reads
    straight, before the formulas on that query's Table; its steps, a shape each, none for a
    query that gives a Table as it is; the New columns on the Table it fills; and each piece
    that reads it or that Table, by name."""

    name: str
    source: str
    is_straight: bool
    steps: list[_Shape]
    formulas: list[_Shape]
    read_by: set[str]

    @property
    def shapes(self) -> list[_Shape]:
        return self.steps + self.formulas

    @property
    def others(self) -> list[str]:
        """Each table or query that a Join, a Stack or SQL as written brings in."""
        read = []
        for shape in self.steps:
            if "other" in shape.answers:
                read.append(str(shape.answers["other"]))
            read += shape.answers.get("others", {}).values()
        return read


@dataclass
class _Drawing:
    """A workbook as SQL Builder draws it: its lines, each after those it reads, the name of the
    one it saves, each source, and what to tell the person who opens it."""

    lines: list[_Line]
    result: str
    sources: list[Table]
    keys: Table | None
    tables_to_keep: list[Table]  # each with a Total Row or values typed over its formulas
    notices: list[str]

    def line(self, name: str) -> _Line:
        [found] = [line for line in self.lines if line.name == name]
        return found

    @property
    def saved_line(self) -> _Line:
        return self.line(self.result)

    def lines_behind(self, name: str) -> list[_Line]:
        """Each other line that line `name` reads, at any depth."""
        read, waiting = [], list(self.line(name).lines_read)
        while waiting:
            line = self.line(waiting.pop())
            if line not in read:
                read.append(line)
                waiting += line.lines_read
        return read


def _opened(book: Workbook | None, problem: str) -> dict[str, object]:
    """A workbook's drawing, as SQL Builder reads it, or the problem that stops it."""
    if book is None:
        return {"problem": problem, "drawing": None}
    try:
        drawing = _drawing_of(book)
    except _CantDraw as why:
        return {"problem": str(why), "drawing": None}
    lines = [{"name": line.name, "start": line.start, "shapes": list(map(asdict, line.shapes))}
             for line in drawing.lines]
    keys = None
    if drawing.keys is not None:
        keys = _table_shown(drawing.keys)
    return {"problem": "", "drawing": {
        "lines": lines, "result": drawing.result,
        "sources": [_table_shown(table) for table in drawing.sources], "keys": keys,
        "tables_to_keep": [_table_shown(table) for table in drawing.tables_to_keep],
        "notice": " ".join(drawing.notices)}}


def _table_shown(table: Table) -> dict[str, object]:
    """A Table's typed columns and rows, and its Total Row's cells, as SQL Builder
    reads them."""
    typed = [column for column in table.columns if column.kind == TYPED]
    rows = zip(*[column.cells for column in typed])
    totals = {}
    if table.has_total_row:
        totals = {column.header: _total_shown(column.total) for column in table.columns}
    return {"name": table.name, "columns": [column.header for column in typed],
            "rows": [list(map(hive_value, row)) for row in rows], "totals": totals}


def _total_shown(total: object) -> dict[str, object]:
    """A Total Row's cell as Excel's file describes it: a label, a SUBTOTAL by its name, any
    other formula, or nothing."""
    if not is_formula(total):
        return {"value": hive_value(total), "label": total if isinstance(total, str) else ""}
    formula = str(total).removeprefix("=")
    subtotal = re.fullmatch(r"SUBTOTAL\((\d+),\s*\w*\[[^\[\]]+\]\)", formula)
    if subtotal is not None and subtotal[1] in TOTAL_ROW_FUNCTIONS:
        return {"formula": formula, "function": TOTAL_ROW_FUNCTIONS[subtotal[1]]}
    return {"formula": formula, "function": "custom"}


def _drawing_of(book: Workbook) -> _Drawing:
    """A workbook's steps as SQL Builder's lines of shapes, joined by the Tables they read, not
    by the order of its sheets; or why SQL Builder can't draw it."""
    _check_it_holds_only_what_can_be_drawn(book)
    tables = {table.name: table for table in tables_of(book).values()
              if not _is_blank_setting(table)}
    keys = None
    for name in list(tables):
        if name.lower() == KEYS.lower():
            keys = tables.pop(name)
    sources = [table for table in tables.values() if not table.loaded_by]
    if not sources:
        raise _CantDraw("Put the source rows in an Excel Table with column names first.")
    queries = _queries_drawn(book, tables)
    if queries:
        named, saved = _lines_named(book)
        lines = _lines_of(queries, tables, named)
        result = _line_saved(lines, saved)
        _put_formulas_of_sources_first(lines, sources, queries, book)
    else:
        with_formulas = [table.name for table in sources if _formula_shapes(table)]
        start = [*with_formulas, sources[0].name][0]
        if len(with_formulas) > 1:
            raise _CantDraw(FORMULAS_READ)
        lines, result = [_Line(start, start, _formula_shapes(tables[start]))], start
    _list_the_columns(lines, sources)
    tables_to_keep = [table for table in tables.values() if table.has_total_row
                      or _has_values_typed_over(table)]
    return _Drawing(lines, result, sources, keys, tables_to_keep,
                    _notices(tables_to_keep) + _notices_of_lines(lines, result))


# What SQL Builder can draw, said of a workbook that holds more.
FORMULAS_READ = ("Put formula columns on a query's result, or on a Table that one query alone "
                 "starts from: any other query that reads the Table would have them too.")
READS_NO_TABLE = ("Each query must start from an Excel Table of the workbook, or from another "
                  "query.")
OPEN_IT_AT_READ_SQL = "open it at Read SQL, which shows the SQL of each of its results"


def _is_blank_setting(table: Table) -> bool:
    """Whether a Table is a Keys or Parameters sheet nobody filled in."""
    if table.name.lower() not in (KEYS.lower(), PARAMETERS.lower()):
        return False
    return all(set(column.cells) <= {None} for column in table.columns)


def _check_it_holds_only_what_can_be_drawn(book: Workbook) -> None:
    if book.pivot_tables or any(query.loads not in ("", query.name) for query in book.queries):
        raise _CantDraw("SQL Builder reads Power Query steps on a sheet. For PivotTables or "
                        f"built-in connections, {OPEN_IT_AT_READ_SQL}.")
    for name in book.defined_names:
        if not name.startswith("_xlnm."):
            raise _CantDraw(f"SQL Builder can't draw the Excel name {name}. To keep it, "
                            f"{OPEN_IT_AT_READ_SQL}.")
    for sheet in book.sheets:
        for place, value in sheet.cells.items():
            if is_formula(value):
                raise _CantDraw(f"Move the formula in {coordinate(*place)} into an Excel Table "
                                "first.")
    for table in tables_of(book).values():
        if not PLAIN_NAME.fullmatch(table.name):
            raise _CantDraw("Give each Table a name made of letters, digits and _.")
        if table.name.lower() in (KEYS.lower(), PARAMETERS.lower()) and (
                table.has_total_row or any(column.kind != TYPED for column in table.columns)):
            raise _CantDraw(f"Use typed values alone in {table.name}.")


def _formula_shapes(table: Table) -> list[_Shape]:
    """A Table's formula columns, each a New column, or a Compare with its group where its
    formula is one SQL Builder writes for that."""
    shapes = []
    before = [column.header for column in table.columns if column.kind == TYPED]
    for column in table.columns:
        if column.kind == TYPED:
            continue
        formulas = {_editable_formula(str(cell), table.name) for cell in column.cells
                    if is_formula(cell)}
        if len(formulas) != 1:
            raise _CantDraw(f"{table.name} needs one formula for all of {column.header}.")
        typed_over = [(row, hive_value(cell)) for row, cell in enumerate(column.cells)
                      if not is_formula(cell)]
        [formula] = formulas
        kind, answers = "new_column", {"name": column.header, "formula": formula}
        compared = _compared_with_its_group(formula, table.name, before)
        if compared is not None:
            kind, answers = "compare", {"name": column.header, **compared}
        shapes.append(_Shape(kind, answers, table=table.name, typed_over=typed_over))
        before.append(column.header)
    return shapes


def _compared_with_its_group(formula: str, table: str, columns: list[str]
                             ) -> dict[str, object] | None:
    """The answers of a Compare with its group, all but its name, that a formula of `table` is:
    `SUM(t[v])`; `SUMIFS(t[v], t[g], [@g])`, a group's total; that with `t[d], "<="&[@d]`, a
    running total; or `COUNTIFS(t[d], ">"&[@d], t[g], [@g])+1`, a rank. None for any other, or
    one that reads a column which isn't one of `columns`, those before it."""
    form = _form_of_a_group(formula)
    if form is None or form.table.lower() not in ("", table.lower()):
        return None
    is_rank = form.value is None
    signs = ROWS_AHEAD if is_rank else ROWS_SO_FAR
    named = {column.lower(): column for column in columns}
    read = [header for header, _ in form.pairs] + ([] if is_rank else [form.value])
    if any(header.lower() not in named for header in read):
        return None
    keys, order = [], []
    for header, criteria in form.pairs:
        direction = _direction_compared(criteria, header, table, signs)
        if direction is None:
            return None
        if direction:
            order.append({"column": named[header.lower()], "direction": direction})
        else:
            keys.append(named[header.lower()])
    if len(order) > 1 or (is_rank and not order):
        return None
    comparison = GROUP_TOTAL
    if order:
        comparison = RANK if is_rank else RUNNING_TOTAL
    return {"comparison": comparison, "keys": keys,
            "column": "" if is_rank else named[form.value.lower()],
            "order": order or [{"column": "", "direction": "ascending"}]}


def _form_of_a_group(formula: str) -> IfsForm | None:
    """The -IFS form of a formula that may compare a row with its group: SUMIFS; SUM of a whole
    column, which matches on none; or COUNTIFS with 1 added. None for any other."""
    try:
        part = read_formula(formula)
        if isinstance(part, Operation) and part.operator == "+" and part.right == Constant(1):
            if isinstance(part.left, Call) and part.left.name == "COUNTIFS":
                return read_ifs(part.left)
        elif isinstance(part, Call) and part.name == "SUMIFS":
            return read_ifs(part)
    except Refused:
        return None
    if (isinstance(part, Call) and part.name == "SUM" and len(part.args) == 1
            and isinstance(part.args[0], WholeColumn)):
        return IfsForm("SUM", part.args[0].table, part.args[0].column, [])
    return None


def _direction_compared(criteria: FormulaPart, header: str, table: str, signs: dict[str, str]
                        ) -> str | None:
    """How an -IFS form compares column `header` with this row's own cell of it: "" for the
    same value, `[@g]`; the direction of ORDERS whose sign it joins on, `"<="&[@d]`; or None
    for anything else."""
    direction, cell = "", criteria
    if isinstance(criteria, Operation) and criteria.operator == "&":
        for each, sign in signs.items():
            if criteria.left == Constant(sign):
                direction, cell = each, criteria.right
    if (isinstance(cell, ThisRow) and cell.table.lower() in ("", table.lower())
            and cell.column.lower() == header.lower()):
        return direction
    return None


def _with_the_columns_listed(shapes: list[_Shape], columns: list[str]
                             ) -> tuple[list[_Shape], list[str]]:
    """The shapes of a line that starts with `columns`, and the columns it gives. A step that
    numbers rows may list fewer columns, or another order, than those before it and its number:
    a Pick after it then gives those listed."""
    line: list[_Shape] = []
    of_the_query = columns
    for shape in shapes:
        if shape.reads_query:
            columns = of_the_query
        columns = columns_after(shape.kind, shape.answers, columns)
        line.append(shape)
        if shape.gives and shape.gives != columns:
            columns = shape.gives
            line.append(replace(shape, kind="pick", answers={"columns": columns, "renames": {}},
                                is_first=False, reads_query="", source=shape.step, gives=[]))
            shape.is_last = shape.loads_no_table = False
        if shape.query:
            of_the_query = columns
    return line, columns


def columns_after(kind: str, answers: dict[str, object], columns: list[str]) -> list[str]:
    """The columns after a shape of `kind`, given those before it, in order."""
    if kind == "pick":
        return [answers["renames"].get(column, column) for column in answers["columns"]]
    if kind == "group":
        return [*answers["keys"], *(total["name"] for total in answers["totals"])]
    if kind == "join":
        return [*columns, *answers["columns"]]
    is_written = kind == "as_written"
    if is_written and answers["part"] == WRITTEN_QUERY:
        return answers["columns"]
    added = []
    if kind in ("new_column", "compare") or (is_written and answers["part"] == WRITTEN_COLUMN):
        added = [answers["name"]]
    elif kind == "keep" and answers["number"]["keeps"]:
        added = [answers["number"]["name"]]
    return [*columns, *added]


def _has_values_typed_over(table: Table) -> bool:
    return any(shape.typed_over for shape in _formula_shapes(table))


def _editable_formula(stored: str, table: str) -> str:
    """A formula as a person types it, [@x], from the form Excel's file holds,
    t[[#This Row],[x]]; text in quotes is left as it is."""
    def typed(found: re.Match[str]) -> str:
        if found[0].startswith('"'):
            return found[0]
        owner = found[1] or found[3] or ""
        if owner and owner.lower() != table.lower():
            raise _CantDraw(f"A formula in {table} reads the same row of another Table.")
        if found[3]:
            return "[@"
        if found[2] is None:
            return ""  # the prefix of a newer function
        return f"[@{found[2]}]" if re.fullmatch(r"\w+", found[2]) else f"[@[{found[2]}]]"
    return STORED_FORMULA.sub(typed, stored.removeprefix("="))


def _queries_drawn(book: Workbook, tables: dict[str, Table]) -> dict[str, _QueryDrawn]:
    """Each Power Query, by its name, after each query it reads."""
    read_by: dict[str, set[str]] = {}
    for piece, read in book.order.items():
        for each in read:
            if each.name != piece.name:
                read_by.setdefault(each.name, set()).add(piece.name)
    by_name = {query.name: query for query in book.queries}
    queries = {}
    for name in [piece.name for piece in book.order if piece.kind == POWER_QUERY]:
        source, is_straight, steps = _query_shapes(by_name[name], book)
        formulas = []
        if name in tables:
            formulas = _formula_shapes(tables[name])
        elif steps:
            steps[-1].loads_no_table = True
        if any(shape.typed_over for shape in formulas):
            raise _CantDraw(f"The rows of {name} can change when its query changes. To keep "
                            f"values typed over formulas, {OPEN_IT_AT_READ_SQL}.")
        if source not in tables and source not in queries:
            raise _CantDraw(READS_NO_TABLE)
        queries[name] = _QueryDrawn(name, source, is_straight, steps, formulas,
                                    read_by.get(name, set()))
    return queries


def _lines_named(book: Workbook) -> tuple[list[str], str]:
    """The names of the lines a workbook of SQL Builder's says it holds, in order, and the one
    it saves; none, and "", where it says nothing, as with one line."""
    names, saved = [], ""
    for sheet in book.sheets:
        for value in sheet.cells.values():
            if isinstance(value, str) and value.startswith(LINES_LABEL):
                names = value.removeprefix(LINES_LABEL).split(", ")
            elif isinstance(value, str) and value.startswith(SAVED_LINE_LABEL):
                saved = value.removeprefix(SAVED_LINE_LABEL)
    return names, saved


def _lines_of(queries: dict[str, _QueryDrawn], tables: dict[str, Table], named: list[str]
              ) -> list[_Line]:
    """The queries as lines: a query goes on with the line of the one it starts from, where
    nothing else reads that one and it isn't the end of a line `named`. Each line has its last
    query's name."""
    line_of: dict[str, _Line] = {}  # by its last query so far, a line after those it reads
    for query in queries.values():
        before = queries.get(query.source)
        line = _Line(query.name, query.source, [])
        if (before is not None and before.name not in named and before.name not in query.others
                and before.read_by == {query.name}):
            line = line_of.pop(before.name)
            line.name = query.name
        elif before is not None:
            _read_as_a_line(query, before)
        line.shapes += query.shapes
        line.queries.append(query.name)
        line_of[query.name] = line
        for other in query.others:
            if other not in tables and other not in queries:
                raise _CantDraw(READS_NO_TABLE)
    for name, line in line_of.items():
        line.lines_read = [other for other in line_of
                           if other != name and (
                               queries[other].read_by & {line.start, *line.queries})]
    return _in_the_order_named(list(line_of.values()), named)


def _read_as_a_line(query: _QueryDrawn, before: _QueryDrawn) -> None:
    """Have `query` start from the line that ends with the query `before`, whose New columns, if
    any, it must read."""
    if query.is_straight and before.formulas:
        raise _CantDraw(f"{query.name} reads the query {before.name} without the formula "
                        f"columns of its Table. Have it read the Table {before.name}, which "
                        "has them.")
    if query.steps:
        query.steps[0].reads_query = ""


def _in_the_order_named(lines: list[_Line], named: list[str]) -> list[_Line]:
    """The lines as `named` lists them, any it doesn't last."""
    by_name = {line.name: line for line in lines}
    listed = [name for name in named if name in by_name]
    return [by_name[name] for name in dict.fromkeys([*listed, *by_name])]


def _line_saved(lines: list[_Line], saved: str) -> str:
    """The name of the line to save: the one the workbook says, else the last."""
    names = [line.name for line in lines]
    return saved if saved in names else names[-1]


def _put_formulas_of_sources_first(lines: list[_Line], sources: list[Table],
                                   queries: dict[str, _QueryDrawn], book: Workbook) -> None:
    """Put the New columns on a Table of typed rows at the front of the line that starts from
    it, the one line that reads that Table."""
    for table in sources:
        shapes = _formula_shapes(table)
        if not shapes:
            continue
        read_by = {piece.name for piece, read in book.order.items()
                   if Piece(EXCEL_TABLE, table.name) in read}
        starting = [line for line in lines if line.start == table.name]
        if len(starting) != 1 or not read_by <= set(starting[0].queries):
            raise _CantDraw(FORMULAS_READ)
        starting[0].shapes[:0] = shapes


def _list_the_columns(lines: list[_Line], sources: list[Table]) -> None:
    """Give each line's shapes the columns before them, each line after those it reads."""
    columns = {}
    for table in sources:
        columns[table.name] = [each.header for each in table.columns if each.kind == TYPED]
    waiting = list(lines)
    while waiting:
        [line, *_] = [each for each in waiting if each.start in columns]
        line.shapes, columns[line.name] = _with_the_columns_listed(
            line.shapes, columns[line.start])
        waiting.remove(line)


def _notices(tables_to_keep: list[Table]) -> list[str]:
    """What saving keeps of the workbook opened, and what it asks of the person."""
    lines = []
    for table in tables_to_keep:
        if table.has_total_row:
            lines.append(f"Saving keeps the Total Row of {table.name}.")
        if _has_values_typed_over(table):
            lines.append(f"Someone typed values over formulas in {table.name}. To save, keep "
                         "those formula columns and leave every source cell in "
                         f"{table.name} unchanged.")
    return lines


def _notices_of_lines(lines: list[_Line], result: str) -> list[str]:
    """Which line's SQL is shown, where a workbook makes more than one table."""
    read: set[str] = set()
    for line in lines:
        read.update(line.lines_read)
    ends = [line.name for line in lines if line.name not in read]
    if len(ends) < 2:
        return []
    return [f"It makes {in_words(ends)}. The SQL shown is that of {result}: choose another at "
            "Save the line, under Save."]


# --- A Power Query's steps, as shapes --------------------------------------------------------


def _query_shapes(query: Query, book: Workbook) -> tuple[str, bool, list[_Shape]]:
    """What a Power Query's first step reads, whether that is another query straight, and its
    steps, a shape each, the Tables they read named in their answers. A query that gives a Table
    as it is has none."""
    try:
        part = read_m(query.m)
    except Refused:
        raise _CantDraw(_undrawn(query, "")) from None
    if not isinstance(part, MLet):
        raise _CantDraw(_undrawn(query, ""))
    reads = {step: _table_read(written) for step, written in part.steps}
    sources = {step: table for step, table in reads.items() if table is not None}
    shapes: list[_Shape] = []
    steps = [(step, written) for step, written in part.steps if step not in sources]
    if not steps and isinstance(part.result, MName) and part.result.name in sources:
        return sources[part.result.name], False, []
    for step, written in _with_numbering_in_one_step(steps):
        try:
            source, shape = _step_shape(written)
            if shapes and source != shapes[-1].step:
                raise _NotAStep
            if not shapes:
                _set_first_source(shape, source, sources, book)
            _name_what_it_brings_in(shape, sources, book)
        except _NotAStep:
            raise _CantDraw(_undrawn(query, step)) from None
        shape.query, shape.step, shape.source = query.name, step, source
        shapes.append(shape)
    if not shapes or part.result != MName(shapes[-1].step) or not RESULT_NAME.search(query.m):
        raise _CantDraw(_undrawn(query, ""))
    shapes[0].is_first = shapes[-1].is_last = True
    return shapes[0].reads_query or shapes[0].table, shapes[0].reads_query != "", shapes


def _set_first_source(shape: _Shape, source: str, sources: dict[str, str],
                      book: Workbook) -> None:
    """Say what a query's first shape reads: a Table, or another query straight."""
    if source not in sources and source in [query.name for query in book.queries]:
        shape.reads_query = source
    else:
        shape.table = _source_table(source, sources)


def _name_what_it_brings_in(shape: _Shape, sources: dict[str, str], book: Workbook) -> None:
    """Name each Table or query a Join, a Stack or SQL as written brings in, in place of the
    query's step that reads it."""
    if "other" in shape.answers:
        shape.answers["other"] = _table_or_query_read(
            str(shape.answers["other"]), sources, book)
    others = shape.answers.get("others", {})
    for name, other in others.items():
        others[name] = _table_or_query_read(other, sources, book)


def _source_table(step: str, sources: dict[str, str]) -> str:
    """The Table a step reads by its place, one of a query's `sources`."""
    if step not in sources:
        raise _NotAStep
    return sources[step]


def _table_or_query_read(step: str, sources: dict[str, str], book: Workbook) -> str:
    """The Table a Join or a Stack brings in, one of a query's `sources`, or another query, by
    its name, whose Table has no formula column of its own to leave out."""
    is_query = step not in sources and step in [query.name for query in book.queries]
    table = tables_of(book).get(step.lower())
    if not is_query or (table is not None and _formula_shapes(table)):
        return _source_table(step, sources)
    return step


def _undrawn(query: Query, step: str) -> str:
    """Why a query can't be drawn, naming the step that stops it, if it is one step."""
    at = f" at its step {step}" if step else ""
    return (f"SQL Builder can't draw the Power Query {query.name}{at}. Use steps it draws, or "
            f"{OPEN_IT_AT_READ_SQL}.")


def _table_read(part: MPart) -> str | None:
    """The Table that `Excel.CurrentWorkbook(){[Name="t"]}[Content]` reads, or None."""
    if (isinstance(part, MField) and part.name == "Content" and isinstance(part.record, MItem)
            and part.record.target == MCall(MName("Excel.CurrentWorkbook"), ())
            and isinstance(part.record.selector, MRecord)):
        named = dict(part.record.selector.fields).get("Name")
        if isinstance(named, MValue):
            return str(named.value)
    return None


def _step_shape(part: MPart) -> tuple[str, _Shape]:
    """The step a shape reads, and the shape, of one step of a query."""
    if not isinstance(part, MCall) or not isinstance(part.function, MName):
        raise _NotAStep
    numbered = _numbered_rows(part)
    if numbered is not None:
        return _numbered_shape(numbered)
    shape_of = STEP_SHAPES.get(part.function.name)
    if shape_of is None:
        raise _NotAStep
    return shape_of(part.args)


def _arguments(part: MPart, function: str, count: int) -> tuple[MPart, ...]:
    """The arguments of a call of `function` with `count` of them."""
    if (not isinstance(part, MCall) or part.function != MName(function)
            or len(part.args) != count):
        raise _NotAStep
    return part.args


def _checked_count(args: tuple[MPart, ...], count: int) -> tuple[MPart, ...]:
    """The arguments, of which there must be `count`."""
    if len(args) != count:
        raise _NotAStep
    return args


def _name_in(part: MPart) -> str:
    """The step or table a name is."""
    if not isinstance(part, MName):
        raise _NotAStep
    return part.name


def _text_in(part: MPart) -> str:
    """A text in quotes."""
    if not isinstance(part, MValue) or not isinstance(part.value, str):
        raise _NotAStep
    return part.value


def _items_in(part: MPart) -> tuple[MPart, ...]:
    """A list's items."""
    if not isinstance(part, MList):
        raise _NotAStep
    return part.items


def _texts_in(part: MPart) -> list[str]:
    """A list of texts, such as {"run_id", "mins"}."""
    return [_text_in(item) for item in _items_in(part)]


def _column_in(part: MPart) -> str:
    """The column of the row `[status]`, or `_[status]`, is."""
    if not isinstance(part, MField) or part.record not in (None, MName("_")):
        raise _NotAStep
    return part.name


def _picked(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.SelectColumns(source, {columns})."""
    source, columns = _checked_count(args, 2)
    return _name_in(source), _Shape("pick", {"columns": _texts_in(columns), "renames": {}})


def _renamed(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.RenameColumns(Table.SelectColumns(source, {columns}), {{old, new}, ..})."""
    selected, renames = _checked_count(args, 2)
    source, shape = _picked(_arguments(selected, "Table.SelectColumns", 2))
    pairs = [_texts_in(pair) for pair in _items_in(renames)]
    if any(len(pair) != 2 for pair in pairs):
        raise _NotAStep
    shape.answers["renames"] = dict(pairs)
    return source, shape


def _filtered(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.SelectRows(source, each [a] = 1 and ([b] = [c] or [b] = null)): conditions joined
    by `and` or `or`, with one level of groups inside, joined by the other."""
    source, kept = _checked_count(args, 2)
    if not isinstance(kept, MEach):
        raise _NotAStep
    if _called(kept.body) == AS_WRITTEN:
        return _name_in(source), _Shape("as_written", _as_written(
            WRITTEN_FILTER, kept.body.args))
    match = "all"
    if isinstance(kept.body, MOperation) and kept.body.operator == MATCHES["any"]:
        match = "any"
    items: list[dict[str, object]] = []
    for side in _joined_sides(kept.body, MATCHES[match]):
        if isinstance(side, MOperation) and side.operator in MATCHES.values():
            items.append({"items": [_condition_in(each)
                                    for each in _joined_sides(side, side.operator)]})
        else:
            items.append(_condition_in(side))
    return _name_in(source), _Shape("filter", {"conditions": {"match": match, "items": items}})


def _joined_sides(part: MPart, operator: str) -> list[MPart]:
    """What a chain of one `operator` joins, whatever brackets stand in it."""
    if isinstance(part, MOperation) and part.operator == operator:
        return _joined_sides(part.left, operator) + _joined_sides(part.right, operator)
    return [part]


def _condition_in(part: MPart) -> dict[str, object]:
    """One comparison of a column with a value, with another column, or with null."""
    if not isinstance(part, MOperation) or part.operator not in COMPARISONS:
        raise _NotAStep
    condition: dict[str, object] = {"column": _column_in(part.left),
                                    "comparison": part.operator, "with": "value", "value": "",
                                    "other": ""}
    if isinstance(part.right, MField):
        return condition | {"with": "column", "other": _column_in(part.right)}
    if isinstance(part.right, MValue) and part.right.value is None:
        for test, operator in BLANK_TESTS.items():
            if operator == part.operator:
                return condition | {"comparison": test}
        raise _NotAStep
    value, is_quoted = _compared_value(part.right)
    if is_quoted:
        # Text with nothing in it is typed as "", as an empty field is no value.
        value = value or '""'
        condition["opened_text"] = value
    return condition | {"value": value}


def _compared_value(part: MPart) -> tuple[str, bool]:
    """A value as SQL Builder's field holds it, and whether the M has it in quotes."""
    sign = ""
    if isinstance(part, MNegative):
        sign, part = "-", part.operand
    if not isinstance(part, MValue) or part.value is None:
        raise _NotAStep
    if isinstance(part.value, bool):
        return str(part.value).lower(), False
    if isinstance(part.value, str):
        return part.value, True
    return sign + format(decimal.Decimal(repr(part.value)), "f"), False


def _grouped(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.Group(source, {keys}, {{name, each List.Sum([column]), type number}, ..}). As in
    M, one key or one total may stand without its list."""
    source, keys, totals = _checked_count(args, 3)
    if isinstance(keys, MValue):
        keys = MList((keys,))
    listed = _items_in(totals)
    if listed and isinstance(listed[0], MValue):
        listed = (totals,)
    if not listed:
        raise _NotAStep
    return _name_in(source), _Shape("group", {
        "keys": _texts_in(keys), "totals": [_total_in(each) for each in listed]})


def _total_in(part: MPart) -> dict[str, object]:
    """One total of a group: {name, each List.Sum([column]), type number}, its type left out or
    a name such as Int64.Type."""
    items = _items_in(part)
    if len(items) == 3 and isinstance(items[2], (MType, MName)):
        items = items[:2]
    name, worked_out = _checked_count(items, 2)
    if not isinstance(worked_out, MEach):
        raise _NotAStep
    total, column = _total_kind(worked_out.body)
    return {"name": _text_in(name), "kind": total, "column": column}


def _total_kind(part: MPart) -> tuple[str, str]:
    """Which total an aggregate is, as SQL Builder names it, and the column it reads, or ""."""
    if part == MCall(MName("Table.RowCount"), (MName("_"),)):
        return COUNT_ROWS, ""
    if isinstance(part, MCall) and part.function == MName("List.Count"):
        [different] = _checked_count(part.args, 1)
        [column] = _arguments(different, "List.Distinct", 1)
        return COUNT_DIFFERENT, _column_in(column)
    if not isinstance(part, MCall) or _name_in(part.function) not in LIST_AGGREGATES:
        raise _NotAStep
    [column] = _checked_count(part.args, 1)
    return _name_in(part.function), _column_in(column)


def _joined(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.ExpandTableColumn(Table.NestedJoin(source, {keys}, other, {other_keys}, "joined",
    JoinKind.LeftOuter), "joined", {columns})."""
    nested, expanded, columns = _checked_count(args, 3)
    source, keys, other, other_keys, made, kind = _arguments(nested, "Table.NestedJoin", 6)
    join_kind = _name_in(kind).removeprefix("JoinKind.")
    if _text_in(made) != _text_in(expanded) or join_kind not in JOIN_KINDS:
        raise _NotAStep
    return _name_in(source), _Shape("join", {
        "other": _name_in(other), "keys": _texts_in(keys), "other_keys": _texts_in(other_keys),
        "kind": join_kind, "columns": _texts_in(columns)})


def _stacked(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.Combine({source, other})."""
    [tables] = _checked_count(args, 1)
    source, other = _checked_count(_items_in(tables), 2)
    return _name_in(source), _Shape("stack", {"other": _name_in(other)})


# --- Hive kept as written --------------------------------------------------------------------


def _as_written(part: str, args: tuple[MPart, ...], name: str = "",
                columns: list[str] | None = None) -> dict[str, object]:
    """The answers of a shape that holds Hive as written: ("the Hive", "why", {{"jobs",
    jobs}}), each table it names with its step."""
    text, why, others = _checked_count(args, 3)
    pairs = [_checked_count(_items_in(pair), 2) for pair in _items_in(others)]
    return {"part": part, "name": name, "written": _text_in(text), "why": _text_in(why),
            "columns": columns or [],
            "others": {_text_in(named): _name_in(step) for named, step in pairs}}


def _written_column(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """Table.AddColumn(source, "name", each SQLBuilder.AsWritten(..))."""
    source, name, worked_out = _checked_count(args, 3)
    if not isinstance(worked_out, MEach) or _called(worked_out.body) != AS_WRITTEN:
        raise _NotAStep
    return _name_in(source), _Shape("as_written", _as_written(
        WRITTEN_COLUMN, worked_out.body.args, _text_in(name)))


def _written_query(args: tuple[MPart, ...]) -> tuple[str, _Shape]:
    """SQLBuilder.AsWritten(source, "the Hive", "why", {columns}, {{"jobs", jobs}})."""
    source, text, why, columns, others = _checked_count(args, 5)
    return _name_in(source), _Shape("as_written", _as_written(
        WRITTEN_QUERY, (text, why, others), columns=_texts_in(columns)))


# --- Rows numbered in their group ------------------------------------------------------------


# What a step that filters numbered rows, or lists their columns, holds: so a Filter or a Pick
# after a shape that numbers rows stays a shape of its own.
NUMBERED_INSIDE = {
    "Table.SelectRows": ("Table.ExpandTableColumn",),
    "Table.SelectColumns": ("Table.ExpandTableColumn", "Table.SelectRows"),
    "Table.RemoveColumns": ("Table.SelectRows",),
}


@dataclass
class _Numbered:
    """Each group's rows numbered in order, as M writes it: Table.Group by `keys`, of the step
    `source`, with an index named `number` of each group's sorted rows, then expanded. `count`
    is how many rows of each group a filter of the number keeps, or 0 with no filter; and
    `columns` what it gives, in order."""

    source: str
    keys: list[str]
    order: list[dict[str, str]]
    number: str
    count: int
    columns: list[str]


def _with_numbering_in_one_step(steps: list[tuple[str, MPart]]) -> list[tuple[str, MPart]]:
    """A query's steps, those that number rows together made one step, each written inside the
    next as SQL Builder writes them. A person, or Copilot from file 12, writes them apart: the
    group, its rows expanded, the filter of the number, and the number taken out."""
    merged: list[tuple[str, MPart]] = []
    for step, written in steps:
        name, before = merged[-1] if merged else ("", None)
        if isinstance(written, MCall) and written.args[:1] == (MName(name),):
            inside = replace(written, args=(before, *written.args[1:]))
            if _goes_on_numbering(before, inside):
                merged[-1] = (step, inside)
                continue
        merged.append((step, written))
    return merged


def _goes_on_numbering(before: MPart, written: MPart) -> bool:
    """Whether `written`, which holds the step `before`, still numbers the rows of a group. A
    step that takes the number out goes on from a filter of it; one that keeps the number is a
    Pick of its own."""
    try:
        numbered = _numbered_rows(written)
        if numbered is None:
            return False
        if _called(written) not in ("Table.SelectColumns", "Table.RemoveColumns"):
            return True
        return _called(before) == "Table.SelectRows" and numbered.number not in numbered.columns
    except _NotAStep:
        return False


def _called(part: MPart) -> str:
    """The name of the function a part calls, or ""."""
    if isinstance(part, MCall) and isinstance(part.function, MName):
        return part.function.name
    return ""


def _numbered_rows(part: MPart) -> _Numbered | None:
    """The numbering a step is, or None where it numbers no group's rows. One that numbers them
    another way than SQL Builder does is no step of SQL Builder's."""
    name = _called(part)
    if name == "Table.ExpandTableColumn":
        return _numbered_and_expanded(part.args)
    if name not in NUMBERED_INSIDE or len(part.args) != 2 or (
            _called(part.args[0]) not in NUMBERED_INSIDE[name]):
        return None
    numbered = _numbered_rows(part.args[0])
    if numbered is None:
        return None
    if name == "Table.SelectRows":
        numbered.count = _count_kept(part.args[1], numbered)
    elif name == "Table.SelectColumns":
        numbered.columns = _texts_in(part.args[1])
    else:
        taken_out = part.args[1]
        if taken_out not in (MValue(numbered.number), MList((MValue(numbered.number),))):
            raise _NotAStep
        numbered.columns = [each for each in numbered.columns if each != numbered.number]
    return numbered


def _numbered_and_expanded(args: tuple[MPart, ...]) -> _Numbered | None:
    """Table.ExpandTableColumn(Table.Group(source, {keys}, {{"rows", each
    Table.AddIndexColumn(Table.Sort(_, {order}), "n", 1, 1)}}), "rows", {columns}), or None for
    the expanding of anything else."""
    if len(args) != 3 or _called(args[0]) != "Table.Group" or len(args[0].args) != 3:
        return None
    source, keys, aggregates = args[0].args
    listed = _items_in(aggregates)
    if len(listed) == 1 and isinstance(listed[0], MList):
        listed = listed[0].items
    if len(listed) not in (2, 3) or not isinstance(listed[1], MEach):
        raise _NotAStep
    index = listed[1].body
    if _called(index) != "Table.AddIndexColumn" or len(index.args) not in (4, 5) or (
            index.args[2:4] != (MValue(1), MValue(1))):
        raise _NotAStep
    of_the_group, order = _arguments(index.args[0], "Table.Sort", 2)
    if of_the_group != MName("_") or _text_in(listed[0]) != _text_in(args[1]):
        raise _NotAStep
    if isinstance(keys, MValue):
        keys = MList((keys,))
    keys, number, expanded = _texts_in(keys), _text_in(index.args[1]), _texts_in(args[2])
    if number not in expanded:
        raise _NotAStep
    return _Numbered(_name_in(source), keys, _order_in(order), number, 0, [*keys, *expanded])


def _order_in(part: MPart) -> list[dict[str, str]]:
    """A Table.Sort's order, {{"dt", Order.Descending}, "run_id"}: each column with its
    direction, ascending where none is given. One column may stand without its list."""
    directions = {name: direction for direction, name in ORDERS.items()}
    if isinstance(part, MValue) or (isinstance(part, MList) and len(part.items) == 2
                                    and isinstance(part.items[1], MName)):
        part = MList((part,))
    order = []
    for item in _items_in(part):
        named = item.items if isinstance(item, MList) else (item,)
        direction = "ascending"
        if len(named) == 2:
            direction = directions.get(_name_in(named[1]), "")
        if len(named) not in (1, 2) or not direction:
            raise _NotAStep
        order.append({"column": _text_in(named[0]), "direction": direction})
    if not order:
        raise _NotAStep
    return order


def _count_kept(part: MPart, numbered: _Numbered) -> int:
    """How many rows of each group `each [n] = 1` or `each [n] <= 3` keeps."""
    test = part.body if isinstance(part, MEach) else None
    if (numbered.count or not isinstance(test, MOperation) or not isinstance(test.right, MValue)
            or _column_in(test.left) != numbered.number):
        raise _NotAStep
    count = test.right.value
    if not isinstance(count, int) or isinstance(count, bool) or count < 1 or (
            test.operator != "<=" and (test.operator, count) != ("=", 1)):
        raise _NotAStep
    return count


def _numbered_shape(numbered: _Numbered) -> tuple[str, _Shape]:
    """The step a numbering reads, and its shape: a Keep where it keeps the first rows of each
    group, else a Compare that gives each row's number."""
    answers = {"keys": numbered.keys, "order": numbered.order}
    is_given = numbered.number in numbered.columns
    if numbered.count:
        return numbered.source, _Shape("keep", answers | {
            "count": str(numbered.count),
            "number": {"name": numbered.number, "keeps": is_given}}, gives=numbered.columns)
    if not is_given:
        raise _NotAStep
    return numbered.source, _Shape("compare", answers | {
        "name": numbered.number, "comparison": ROW_NUMBER, "column": ""},
        gives=numbered.columns)


# Each step's M function, by the shape it is read into: the templates sql_builder/steps.py's
# STEPS fills to write them. tests/test_sql_builder.py opens a workbook of each.
STEP_SHAPES: dict[str, Callable[[tuple[MPart, ...]], tuple[str, _Shape]]] = {
    "Table.SelectColumns": _picked, "Table.RenameColumns": _renamed,
    "Table.SelectRows": _filtered, "Table.Group": _grouped,
    "Table.ExpandTableColumn": _joined, "Table.Combine": _stacked,
    "Table.AddColumn": _written_column, AS_WRITTEN: _written_query,
}
