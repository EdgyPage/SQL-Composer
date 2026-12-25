"""What a query's columns hold, on the workbooks that broke ticket 60's rules (Toolbox 9, ticket
62): each workbook's Table `rows`, a query over it, and a formula beside the query's Table.

The rows of every test are worked out by hand, as Excel shows them, and its Hive runs on the
check's executor with `test_one_copy.HIVE`, Hive 3.1.3's functions written from its source. What
stands in the Table the query loads is blank, or not what the query gives, so no test passes by
reading it. `test_one_copy.py` holds random chains of such steps against its own evaluator.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pytest
from test_one_copy import HIVE, Held, column_of, expression, nodes, ran
from test_workbook_hive import workbook

from sqlglot_composer.sql_builder.core.writing import read_hive
from sqlglot_composer.sql_builder.workbooks.formulas import MARK, REFUSED, Note
from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive

Rows = list[list[object]]

COLUMNS = ["id", "n", "dt", "late", "gap", "m", "t", "ok"]
ROWS: Rows = [
    [1, 5, "2026-09-24", "2026-09-30", 3, 2, "ab", True],
    [2, -7, "2026-01-31", None, None, 4, "data", None],
    [3, 0, "2026-12-01", "2026-12-05", 4, 5, "Abc", False],
]
OTHER: Rows = [["id", "v", "day", "flag"], [1, 10, "2026-02-01", True],
               [2, 20, "2026-02-02", False], [3, 30, "2026-02-03", True]]
FEWER: Rows = [["id", "v", "day", "flag"], [1, 10, "2026-02-01", True],
               [9, 90, "2026-02-09", False]]


@dataclass
class Converted:
    """A formula's column x: its value for each id, the Hive of x with no table's name in it,
    and the notes on x."""

    values: dict[object, object]
    x: str
    notes: list[Note]

    def marks(self, rule: str) -> list[str]:
        """The text of each mark of a rule on x, such as M1."""
        return [note.text for note in self.notes if note.kind == MARK and note.rule == rule]


@dataclass
class Book:
    """A workbook to convert: the Tables a query reads, `rows` with a formula column for each of
    `formulas`; and the query's steps, S0 on, reading Source, the Table rows, and Other."""

    formulas: dict[str, str] = field(default_factory=dict)
    steps: tuple[str, ...] = ()
    rows: Rows = field(default_factory=lambda: ROWS)
    columns: list[str] = field(default_factory=lambda: COLUMNS)
    other: Rows = field(default_factory=lambda: OTHER)


def beside_rows(formula: str, book: Book | None = None) -> Converted:
    """The formula column x beside the Table rows itself, with no query."""
    book = book or Book()
    made = {**book.formulas, "x": formula}
    return converted({"rows": [[*book.columns, *made],
                               *([*row, *made.values()] for row in book.rows)]}, "rows", book)


def beside_query(formula: str, columns: str, book: Book) -> Converted:
    """The formula column x beside the Table made, which a query picks `columns` for after the
    book's steps."""
    picked = columns.split()
    last = f"S{len(book.steps) - 1}" if book.steps else "Source"
    listed = ", ".join(f'"{column}"' for column in picked)
    steps = [f'Source = {table_in_m("rows")}', f'Other = {table_in_m("other")}',
             *(f"S{number} = {step}" for number, step in enumerate(book.steps)),
             f"Made = Table.SelectColumns({last}, {{{listed}}})"]
    query = "let\n    " + ",\n    ".join(steps) + "\nin\n    Made"
    tables = {"rows": [[*book.columns, *book.formulas],
                       *([*row, *book.formulas.values()] for row in book.rows)],
              "made": [[*picked, "x"], *([None] * len(picked) + [formula] for _ in range(2))]}
    return converted(tables, "made", book, (("made", query),))


def table_in_m(name: str) -> str:
    return f'Excel.CurrentWorkbook(){{[Name="{name}"]}}[Content]'


def converted(tables: dict[str, Rows], final: str, book: Book,
              queries: tuple[tuple[str, str], ...] = ()) -> Converted:
    """The column x of a final, run over the source Tables' rows alone."""
    given = workbook_hive(workbook({**tables, "other": book.other}, queries=queries),
                          database="ops")
    assert final in given.finals, [note.text for note in given.notes]
    hive = hive_texts(given)[final]
    sources = {"rows": as_held(book.columns, book.rows),
               "other": as_held(book.other[0], book.other[1:])}
    values = {row[0]: row[-1] for row in ran(hive, sources, HIVE)}
    return Converted(values, column_of(hive, "x"),
                     [note for note in given.notes if note.where == f"{final}[x]"])


def as_held(columns: list[str], rows: Rows) -> Held:
    return Held(columns, [dict(zip(columns, row, strict=True)) for row in rows])


def functions_in(hive: str) -> set[str]:
    """The kind of each part of an expression, as sqlglot names it, such as datediff."""
    (tree,) = read_hive(f"SELECT {hive}")
    return {node.key for node in tree.walk()}


def texts_in(hive: str) -> set[str]:
    """Each text an expression writes out, such as '' and 'none'."""
    (tree,) = read_hive(f"SELECT {hive}")
    return {node.this for node in nodes(tree, "literal") if node.is_string}


def join_other(kind: str, *columns: str) -> str:
    """A query's step joining Other to Source by id."""
    listed = ", ".join(f'"{column}"' for column in columns)
    return ('Table.ExpandTableColumn(Table.NestedJoin(Source, {"id"}, Other, {"id"}, "joined", '
            f'JoinKind.{kind}), "joined", {{{listed}}})')


# --- 1. "" beside a date or a number is a blank ----------------------------------------------


def test_a_date_or_the_date_for_its_blank_is_a_date() -> None:
    given = beside_query("=[@end]-[@dt]", "id dt end",
                         Book({"end": '=IF([@late]="",[@dt],[@late])'}))
    assert given.values == {1: 6, 2: 0, 3: 4}
    assert "datediff" in functions_in(given.x)


def test_the_later_of_a_date_and_a_blank_is_a_date() -> None:
    given = beside_query("=[@end]+1", "id end", Book({"end": "=MAX([@dt],[@late])"}))
    assert given.values == {1: "2026-10-01", 2: "2026-02-01", 3: "2026-12-06"}


def test_a_date_looked_up_or_no_text_is_a_date() -> None:
    book = Book({"seen": '=IFERROR(XLOOKUP([@id],other[id],other[day]),"")'},
                ('Table.SelectRows(Source, each [seen] <> "")',), other=FEWER)
    given = beside_query("=[@seen]-7", "id seen", book)
    assert given.values == {1: "2026-01-25"}


def test_a_date_or_no_text_is_a_date_where_a_query_drops_the_rows_with_none() -> None:
    book = Book({"done": '=IF([@n]>0,[@dt],"")'},
                ('Table.SelectRows(Source, each [done] <> "")',))
    given = beside_query("=[@late]-[@done]", "id late done", book)
    assert given.values == {1: 6}


@pytest.mark.parametrize("in_a_query", [True, False], ids=["a query's", "its own Table's"])
def test_a_date_or_no_text_is_a_date_that_may_be_blank(in_a_query: bool) -> None:
    formula = '=IF([@done]="","open",[@done]-[@dt])'
    book = Book({"done": '=IF([@late]="","",[@late])'})
    if in_a_query:
        given = beside_query(formula, "id dt done", book)
    else:
        given = beside_rows(formula, book)
    assert {key: str(value) for key, value in given.values.items()} == {
        1: "6", 2: "open", 3: "4"}
    assert "datediff" in functions_in(given.x)


def test_a_querys_blank_date_replaced_by_no_text_is_a_date() -> None:
    book = Book(steps=(
        'Table.ReplaceValue(Source, null, "", Replacer.ReplaceValue, {"late"})',
        'Table.SelectRows(S0, each [late] <> "")'))
    given = beside_query("=[@late]-[@dt]", "id dt late", book)
    assert given.values == {1: 6, 3: 4}


@pytest.mark.parametrize("steps", [
    (), ('Table.SelectRows(Source, each [pos] <> "")',)], ids=["every row", "none blank"])
def test_count_counts_the_numbers_of_a_column_of_numbers_or_no_text(steps: tuple[str, ...]
                                                                    ) -> None:
    given = beside_query("=COUNT([pos])", "id pos",
                         Book({"pos": '=IF([@n]>=0,[@n],"")'}, steps))
    assert set(given.values.values()) == {2}


# --- 2. A running total is refused only where it must be wrong -------------------------------

# The n of every row before this one, by id: 0, then 5, then 5 and -7.
RUNNING = '=SUMIFS([n],[id],"<="&[@id],[n],"<>"&[@n])'


def test_a_running_total_beside_a_division_by_a_number_is_written() -> None:
    given = beside_query(RUNNING, "id n hrs", Book({"hrs": "=[@n]/60"}))
    assert given.values == {1: 0, 2: 5, 3: -2}
    assert [note.text for note in given.notes if note.kind == REFUSED] == []


def test_a_running_total_beside_a_left_joins_column_is_written_and_marked() -> None:
    given = beside_query(RUNNING, "id n v", Book(steps=(join_other("LeftOuter", "v"),)))
    assert given.values == {1: 0, 2: 5, 3: -2}
    assert [note.text for note in given.notes if note.kind == REFUSED] == []
    assert any("blank" in note.text and re.search(r"\bv\b", note.text)
               for note in given.notes if note.kind == MARK)


# --- 3. What a division gives is blank only where it can be ----------------------------------


@pytest.mark.parametrize("book", [
    Book({"hrs": "=[@n]/60"}),
    Book({"hrs": "=[@n]/[@m]"}),
    Book({"hrs": "=[@gap]/60"}),
    Book(steps=('Table.AddColumn(Source, "hrs", each [n] / 60)',)),
    Book(steps=('Table.AddColumn(Source, "hrs", each Number.Round([n] / 60, 2))',)),
    Book(steps=('Table.AddColumn(Source, "hrs", each if [gap] = null then 0 else [gap])',)),
], ids=["by a number", "by a column with no 0", "of a blank read as 0",
        "by a number in M", "rounded in M", "a blank M fills"])
def test_a_column_that_cant_be_blank_is_read_as_it_is(book: Book) -> None:
    given = beside_query("=[@hrs]*2", "id hrs", book)
    assert given.x == expression("hrs * 2")
    assert given.marks("M1") == []


@pytest.mark.parametrize("book", [
    Book({"hrs": "=60/[@n]"}),
    Book(steps=('Table.AddColumn(Source, "hrs", each [gap] / 60)',)),
], ids=["by a column with a 0", "of a column with a blank in M"])
def test_a_division_that_can_be_blank_is_still_read_as_0(book: Book) -> None:
    given = beside_query("=[@hrs]*2", "id hrs", book)
    assert given.x == expression("COALESCE(hrs, 0) * 2")
    assert len(given.marks("M1")) == 1


# --- 4. Columns named by loaded rows, and headers --------------------------------------------


def test_a_pivots_columns_from_a_querys_column_are_marked_as_excels_last_load() -> None:
    first = (f'let\n    Source = {table_in_m("rows")},\n'
             '    Made = Table.SelectColumns(Source, {"id", "t", "n"})\nin\n    Made')
    second = (f'let\n    Source = {table_in_m("first")},\n    Made = Table.Pivot(Source, '
              'List.Distinct(Source[t]), "t", "n", List.Sum)\nin\n    Made')
    cells: Rows = [["id", "t", "n"], [1, "ab", 5], [2, "cd", 7]]
    given = workbook_hive(workbook(
        {"rows": cells, "first": cells,
         "made": [["id", "ab", "cd"], [1, 5, None], [2, None, 7]]},
        queries=(("first", first), ("made", second))), database="ops")
    marked = [note.text for note in given.notes if note.kind == MARK and note.rule == "M2"]
    assert len(marked) == 1
    assert "last load" in marked[0]


@pytest.mark.parametrize(("query_column", "header", "hive", "excel"), [
    ("n", "N", "N + 1", {1: 6, 2: -6, 3: 1}),
    ("dt", "Dt", "DATE_ADD(Dt, 1)", {1: "2026-09-25", 2: "2026-02-01", 3: "2026-12-02"})])
def test_a_header_that_differs_in_case_alone_finds_its_step(
        query_column: str, header: str, hive: str, excel: dict[object, object]) -> None:
    query = (f'let\n    Source = {table_in_m("rows")},\n'
             f'    Made = Table.SelectColumns(Source, {{"id", "{query_column}"}})\n'
             'in\n    Made')
    made = [["id", header, "x"], *([None, None, f"=[@{header}]+1"] for _ in range(2))]
    given = converted({"rows": [COLUMNS, *ROWS], "made": made}, "made", Book(),
                      (("made", query),))
    assert given.x == expression(hive)
    assert given.values == excel


# --- 5. TRIM of a text that joining or SUBSTITUTE leaves with two spaces together ------------

NAMES = ["id", "first", "middle", "last"]
PEOPLE: Rows = [[1, "Ann", "B", "Lee"], [2, "Bo", None, "Ray"]]
JOINED = '[@first]&" "&[@middle]&" "&[@last]'


def test_trim_of_a_text_joined_round_a_blank_joins_the_spaces_left() -> None:
    given = beside_rows(f"=TRIM({JOINED})", Book(rows=PEOPLE, columns=NAMES))
    assert given.values == {1: "Ann B Lee", 2: "Bo Ray"}


def test_trim_of_a_querys_text_joined_round_a_blank_joins_the_spaces_left() -> None:
    given = beside_query("=TRIM([@full])", "id full",
                         Book({"full": f"={JOINED}"}, rows=PEOPLE, columns=NAMES))
    assert given.values == {1: "Ann B Lee", 2: "Bo Ray"}


def test_trim_of_a_substitute_by_two_spaces_joins_them() -> None:
    given = beside_rows('=TRIM(SUBSTITUTE([@tag],"-","  "))',
                        Book(rows=[[1, "night-load"], [2, "x"]], columns=["id", "tag"]))
    assert given.values == {1: "night load", 2: "x"}


# --- 6. AND and OR leave out a blank cell ----------------------------------------------------


@pytest.mark.parametrize(("formula", "excel"), [
    ("=AND([@id]>0,[@gap])", {1: True, 2: True, 3: True}),
    ("=AND([@id]>0,[@ok])", {1: True, 2: True, 3: False}),
    ("=OR([@id]>5,[@gap])", {1: True, 2: False, 3: True}),
    ('=IF(AND([@id]>0,[@gap]),"yes","no")', {1: "yes", 2: "yes", 3: "yes"}),
], ids=["AND, a number", "AND, a truth", "OR, a number", "inside IF"])
def test_and_and_or_leave_out_a_blank_cell(formula: str, excel: dict[object, object]) -> None:
    assert beside_rows(formula).values == excel


def test_and_leaves_out_a_blank_a_left_join_gives() -> None:
    given = beside_query("=AND([@id]>0,[@v])", "id v",
                         Book(steps=(join_other("LeftOuter", "v"),), other=FEWER))
    assert given.values == {1: True, 2: True, 3: True}


@pytest.mark.parametrize(("formula", "excel"), [
    ('=[@ok]&"!"', {1: "TRUE!", 2: "!", 3: "FALSE!"}),
    ('=CONCAT([@ok],"!")', {1: "TRUE!", 2: "!", 3: "FALSE!"}),
    ("=LEN([@ok])", {1: 4, 2: 0, 3: 5}), ("=LEFT([@ok],1)", {1: "T", 2: "", 3: "F"}),
    ("=UPPER([@ok])", {1: "TRUE", 2: "", 3: "FALSE"})])
def test_a_blank_truth_read_as_text_is_no_text(formula: str, excel: dict[object, object]
                                               ) -> None:
    assert beside_rows(formula).values == excel


@pytest.mark.parametrize(("formula", "excel"), [
    ('=[@gap]&"!"', {2: "!"}), ('="#"&[@id]&[@gap]', {2: "#2"}),
    ('=CONCAT([@gap],"!")', {2: "!"}), ("=LEFT([@gap],1)", {2: ""}), ("=LEN([@gap])", {2: 0}),
    ("=TRIM([@gap])", {2: ""})])
@pytest.mark.parametrize("in_a_query", [True, False], ids=["a query's", "its own Table's"])
def test_a_blank_number_read_as_text_is_no_text(
        formula: str, excel: dict[object, object], in_a_query: bool) -> None:
    if in_a_query:
        given = beside_query(formula, "id gap", Book())
    else:
        given = beside_rows(formula)
    assert {row: given.values[row] for row in excel} == excel


def test_a_column_of_blanks_alone_joined_as_text_is_no_text() -> None:
    given = beside_rows('=[@gap]&"!"', Book(rows=[[1, None], [2, None]], columns=["id", "gap"]))
    assert given.values == {1: "!", 2: "!"}


# --- 7. A date looked up, a blank asked for, MIN and MAX, and IF's condition -----------------


def test_a_day_after_a_date_looked_up_is_a_date() -> None:
    given = beside_rows("=XLOOKUP([@id],other[id],other[day])+1")
    assert given.values == {1: "2026-02-02", 2: "2026-02-03", 3: "2026-02-04"}
    assert "tsordsadd" in functions_in(given.x)


def test_a_number_compared_with_no_text_asks_whether_it_is_blank() -> None:
    given = beside_rows('=IF([@gap]="","none","some")')
    assert given.values == {1: "some", 2: "none", 3: "some"}
    assert texts_in(given.x) == {"none", "some"}


@pytest.mark.parametrize(("formula", "excel"), [
    ("=MIN([@n],[@gap])", {1: 5, 2: 4, 3: -7}), ("=MAX([@n],[@gap])", {1: 5, 2: 6, 3: -7})])
def test_min_and_max_leave_out_a_blank(formula: str, excel: dict[object, object]) -> None:
    given = beside_rows(formula, Book(rows=[[1, 5, None], [2, 6, 4], [3, -7, None]],
                                      columns=["id", "n", "gap"]))
    assert given.values == excel


@pytest.mark.parametrize(("formula", "excel"), [
    ('=IF([@late],"yes","no")', {1: "yes", 2: "no", 3: "yes"}),
    ('=IF([@ok],"yes","no")', {1: "yes", 2: "no", 3: "no"})], ids=["a date", "a truth"])
@pytest.mark.parametrize("in_a_query", [True, False], ids=["a query's", "its own Table's"])
def test_a_date_or_a_truth_as_ifs_condition_is_never_compared_as_text(
        formula: str, excel: dict[object, object], in_a_query: bool) -> None:
    if in_a_query:
        given = beside_query(formula, "id late ok", Book())
    else:
        given = beside_rows(formula)
    assert given.values == excel
    assert texts_in(given.x) == {"yes", "no"}
