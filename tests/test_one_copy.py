"""One copy of the converter's rules (Toolbox 9, ticket 60).

The Toolbox converts the workbook SQL Builder saves, and the Workbook check runs the Hive
on sqlglot's executor. SQL Builder shows both, by `sql_builder/workbooks/builder_answers.py`,
and works nothing out itself (tickets 58 and 64). Three things are held here:

- **Hive's own answers.** `HIVE_SAYS` lists what Hive 3.1.3 gives, each line with the place in
  its source that says so. `HIVE` writes those functions out as the source does, apart from the
  Toolbox: the third opinion. Both it and the check's executor are held to every line.
- **The differential.** Each case of `CASES` is drawn in SQL Builder, saved and
  converted. The check's executor must give the rows the third opinion gives, and so must the
  Toolbox's answer to SQL Builder, over the same pasted rows.
- **The converter reads the steps.** What stands in a Table a query loads never changes the
  Hive; an empty Table is empty; and RIGHT, LEFT, MID, TRIM, AND and OR are Excel's.

The rows a query runs over are the source Tables', as a warehouse would hold them: this file
gives them to the executor itself, and never reads the check's own stand-ins for them.

- **Random chains** (ticket 62). Queries of random steps, from fixed seeds, and formulas beside
  them give the rows `random_chains.py`'s own evaluator gives.
"""

from __future__ import annotations

import datetime
import inspect
import json
import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from builder_notebook import (
    Work, blank, grouped, inside, keeping, run_work, with_column, with_value,
)
from random_chains import (
    JOIN_KINDS,
    MADE as CHAIN_COLUMNS,
    OTHER_ROWS as CHAIN_OTHER,
    TYPED_ROWS,
    Chain,
    random_chain,
)
from test_workbook_hive import workbook

from sqlglot_composer.sql_builder.core.shared import number_read_from
from sqlglot_composer.sql_builder.core.writing import read_hive, sql_text
from sqlglot_composer.sql_builder.hive_executor import run_on_executor
from sqlglot_composer.sql_builder.workbooks.builder_answers import answer
from sqlglot_composer.sql_builder.workbooks.check import (
    WORKED_OUT_LABEL,
    WORKBOOK_FUNCTIONS,
    CheckedFinal,
    FinalHive,
    check_workbook,
)
from sqlglot_composer.sql_builder.workbooks.formulas import MARK, REFUSED, Note
from sqlglot_composer.sql_builder.workbooks.hive import hive_texts, workbook_hive
from sqlglot_composer.sql_builder.workbooks.reader import Workbook, read_workbook

ROOT = Path(__file__).resolve().parent.parent
Functions = dict[str, Callable[..., object]]
Rows = list[tuple[object, ...]]


# --- Hive's own answers: the third opinion ---------------------------------------------------


def text_of(value: object) -> str:
    """A value as Hive's text converter writes it: a boolean is TRUE or FALSE."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def null_if_any(work: Callable[..., object], read: Callable[[object], object] = lambda v: v
                ) -> Callable[..., object]:
    """`work` on each value as `read` reads it, or NULL where any is NULL."""
    def worked(*given: object) -> object:
        values = [None if value is None else read(value) for value in given]
        return None if any(value is None for value in values) else work(*values)
    return worked


def of_numbers(work: Callable[..., object]) -> Callable[..., object]:
    return null_if_any(work, lambda v: number_read_from(v) if isinstance(v, str) else v)


def of_texts(work: Callable[..., object]) -> Callable[..., object]:
    return null_if_any(work, text_of)


def rounded(value: float, places: float = 0) -> float:
    if not math.isfinite(value):
        return value
    # Decimal's scale can't be below 0 in quantize's result, so it is worked out in steps.
    step = Decimal(1).scaleb(-int(places))
    given = (Decimal(repr(value)) / step).quantize(Decimal(1), rounding=ROUND_HALF_UP) * step
    return int(given) if isinstance(value, int) else float(given)


def rounded_to_even(value: float, places: float = 0) -> float:
    step = Decimal(1).scaleb(-int(places))
    given = (Decimal(repr(value)) / step).quantize(Decimal(1), rounding=ROUND_HALF_EVEN) * step
    return int(given) if isinstance(value, int) else float(given)


def positive_remainder(left: float, right: float) -> float | None:
    if right == 0:
        return None
    return math.fmod(math.fmod(left, right) + right, right)


def power(base: float, exponent: float) -> float:
    """Java's Math.pow, which stops at nothing: 0 to a negative power is infinite, and a
    negative number to a power that isn't whole is NaN."""
    try:
        return math.pow(base, exponent)
    except ZeroDivisionError:
        return math.inf
    except ValueError:
        return math.inf if base == 0 else math.nan


def part_of_text(value: object, start: int, length: int | None = None) -> str:
    text = text_of(value)
    start = int(start)
    if (length is not None and length <= 0) or abs(start) > len(text):
        return ""
    begin = start - 1 if start > 0 else len(text) + start if start < 0 else 0
    return text[begin:] if length is None else text[begin:begin + int(length)]


def day_read_from(value: object, *_: object) -> datetime.date | None:
    """The day a text or a date holds, or NULL where a text holds none."""
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def days_between(end: object, start: object, *_: object) -> int | None:
    days = day_read_from(end), day_read_from(start)
    return None if None in days else (days[0] - days[1]).days


def date_written(value: object, pattern: str, *_: object) -> str | None:
    """DATE_FORMAT's text, its pattern as sqlglot reads it: 'yyyy-MM' is '%Y-%mstrict'."""
    day = day_read_from(value)
    return None if day is None else day.strftime(pattern.replace("strict", ""))


def picked(pick: Callable[[list[object]], object]) -> Callable[..., object]:
    """LEAST or GREATEST, whose values after the first sqlglot may pass as one list."""
    def of_all(first: object, *rest: object) -> object:
        listed = len(rest) == 1 and isinstance(rest[0], (list, tuple))
        values = [first, *(rest[0] if listed else rest)]
        return None if any(value is None for value in values) else pick(values)
    return of_all


# Hive 3.1.3's functions, by sqlglot's name for each, written from its source.
HIVE: Functions = {
    **WORKBOOK_FUNCTIONS,
    "ABS": of_numbers(abs), "FLOOR": of_numbers(lambda x, *_: math.floor(x)),
    "SQRT": of_numbers(lambda x: None if x < 0 else math.sqrt(x)),
    "ROUND": of_numbers(rounded), "BROUND": of_numbers(rounded_to_even),
    "TIMETOSTR": null_if_any(date_written), "PMOD": of_numbers(positive_remainder),
    "POW": of_numbers(power), "DIV": of_numbers(lambda a, b: None if b == 0 else a / b),
    "LEAST": picked(min), "GREATEST": picked(max),
    "UPPER": of_texts(str.upper), "LOWER": of_texts(str.lower),
    "TRIM": of_texts(lambda text, *_: text.strip(" ")), "LENGTH": of_texts(len),
    "REPLACE": of_texts(str.replace), "TSORDSTODATE": null_if_any(day_read_from),
    "SUBSTRING": null_if_any(part_of_text), "DATEDIFF": null_if_any(days_between),
    "CONCAT": of_texts(lambda *parts: "".join(parts)),
    "SAFECONCAT": of_texts(lambda *parts: "".join(parts)),
}

# What Hive 3.1.3 gives for an expression on the row a, b, and the line of its source that says
# so, read at the tag rel/release-3.1.3.
ROUND = "RoundUtils: BigDecimal.valueOf(input).setScale(scale, RoundingMode.HALF_UP)"
BROUND = "RoundUtils: BigDecimal.valueOf(input).setScale(scale, RoundingMode.HALF_EVEN)"
DATE_FORMAT = "GenericUDFDateFormat: new SimpleDateFormat(fmtStr), formatter.format(date)"
DATEDIFF = "GenericUDFDateDiff: if (start == null || end == null) return null"
DIVIDE = "GenericUDFOPDivide: if (right.get() == 0.0) return null"
FLOOR = "GenericUDFFloor: (long) Math.floor(input.get())"
SQUARE_ROOT = "UDFSqrt: if (a.get() < 0) return null"
PMOD = ("GenericUDFPosMod: if (right.get() == 0) return null; "
        "((left.get() % right.get()) + right.get()) % right.get()")
POWER = "GenericUDFPower: Math.pow(base, power)"
NWAY = "GenericUDFBaseNwayCompare: if (ai == null) return null"
SUBSTR = "UDFSubstr: if (Math.abs(pos) > inputLen) return null, and evaluate gives empty text"
TEXT = "PrimitiveObjectInspectorConverter.TextConverter: trueBytes = {'T', 'R', 'U', 'E'}"
OF_A_NUMBER = "PrimitiveObjectInspectorConverter.StringConverter: any primitive, as text"
HIVE_SAYS: list[tuple[str, object, object, object, str]] = [
    ("ROUND(a, b)", 2.5, 0, 3.0, ROUND),
    ("ROUND(a, b)", -2.5, 0, -3.0, ROUND),
    ("ROUND(a, b)", 1.25, 1, 1.3, ROUND),
    ("ROUND(a, b)", 1.005, 2, 1.01, ROUND),
    ("ROUND(a, b)", 5, -1, 10, ROUND),
    ("ROUND(a)", 0.5, None, 1.0, ROUND),
    ("BROUND(a, b)", 2.5, 0, 2.0, BROUND),
    ("BROUND(a, b)", 3.5, 0, 4.0, BROUND),
    ("BROUND(a, b)", 0.125, 2, 0.12, BROUND),
    ("BROUND(a, b)", -2.5, 0, -2.0, BROUND),
    ("BROUND(a)", 1.5, None, 2.0, BROUND),
    ("DATE_FORMAT(a, 'yyyy-MM')", "2026-09-24", None, "2026-09", DATE_FORMAT),
    ("DATE_FORMAT(a, 'yyyy-MM-dd')", "2026-09-04", None, "2026-09-04", DATE_FORMAT),
    ("DATEDIFF(a, b)", "2026-09-30", "2026-09-24", 6, DATEDIFF),
    ("DATEDIFF(a, b)", "2026-09-30", None, None, DATEDIFF),
    ("DATEDIFF(a, b)", "", "2026-09-24", None, "GenericUDFDateDiff: a text it can't parse is "
     "null"),
    ("a / b", 6, 0, None, DIVIDE),
    ("a / b", 6, 4, 1.5, DIVIDE),
    ("FLOOR(a)", -0.5, None, -1, FLOOR),
    ("FLOOR(a / 3)", 10, None, 3, FLOOR),
    ("SQRT(a)", 9, None, 3.0, SQUARE_ROOT),
    ("SQRT(a)", -9, None, None, SQUARE_ROOT),
    ("PMOD(a, b)", -7, 3, 2, PMOD),
    ("PMOD(a, b)", 5, -3, -1, PMOD),
    ("PMOD(a, b)", 1.25, 0.5, 0.25, PMOD),
    ("PMOD(a, b)", 5, 0, None, PMOD),
    ("POWER(a, b)", 0, -2, math.inf, POWER),
    ("POWER(a, b)", -2.5, 0.5, math.nan, POWER),
    ("LEAST(a, b, 4)", 5, 3, 3, NWAY),
    ("GREATEST(a, b, 4)", 5, 3, 5, NWAY),
    ("LEAST(a, b)", "2026-09-24", "2026-01-31", "2026-01-31", NWAY),
    ("LEAST(a, b)", 5, None, None, NWAY),
    ("GREATEST(a, b)", 5, None, None, NWAY),
    ("SUBSTR(a, b)", "ab", -3, "", SUBSTR),
    ("SUBSTR(a, b)", "abcd", -3, "bcd", SUBSTR),
    ("SUBSTR(a, b)", "abcd", 0, "abcd", SUBSTR),
    ("SUBSTR(a, b, 2)", "abcd", 0, "ab", SUBSTR),
    ("SUBSTR(a, b, 2)", "abcd", 9, "", SUBSTR),
    ("SUBSTR(a, 1, b)", "abcd", -1, "", "UDFSubstr: if (len.get() <= 0) return r, empty"),
    ("CONCAT(a, b)", True, "!", "TRUE!", TEXT),
    ("CONCAT(a, b)", "is ", False, "is FALSE", TEXT),
    ("UPPER(a)", 2.5, None, "2.5", OF_A_NUMBER),
    ("LOWER(a)", True, None, "true", OF_A_NUMBER),
    ("SUBSTR(a, 1, 2)", 12345, None, "12", OF_A_NUMBER),
]


@dataclass
class Held:
    """A table as a warehouse holds it: its columns, and its rows, of which it may have none."""

    columns: list[str]
    rows: list[dict[str, object]]


def held(*rows: dict[str, object]) -> Held:
    return Held(list(rows[0]), list(rows))


def ran(hive: str, tables: dict[str, Held], functions: Functions = WORKBOOK_FUNCTIONS) -> Rows:
    """The rows a query gives over `tables`, all in the database ops, on the check's executor;
    with `HIVE`'s functions in place of its own, the third opinion's."""
    (tree,) = read_hive(hive)
    types = {name: types_of(table) for name, table in tables.items()}
    rows = {name: table.rows for name, table in tables.items()}
    return run_on_executor(tree, {"ops": types}, {"ops": rows}, functions)[1]


def types_of(table: Held) -> dict[str, str]:
    """Each column's Hive type, from the values in it; text where it holds none."""
    names = {bool: "boolean", int: "bigint", float: "double", str: "string"}
    types = {}
    for column in table.columns:
        kinds = {type(row[column]) for row in table.rows if row[column] is not None}
        kinds = {float} if kinds == {int, float} else kinds
        types[column] = names[kinds.pop()] if len(kinds) == 1 else "string"
    return types


def is_same(one: object, other: object) -> bool:
    """Whether two values are the same, typed: a whole number and a decimal of one value are,
    and TRUE and 1 are not."""
    if isinstance(one, bool) or isinstance(other, bool) or one is None or other is None:
        return one is other
    if isinstance(one, (int, float)) and isinstance(other, (int, float)):
        return (math.isnan(one) and math.isnan(other)
                or math.isclose(one, other, rel_tol=1e-9, abs_tol=1e-12))
    return type(one) is type(other) and one == other


@pytest.mark.parametrize(("hive", "a", "b", "given", "source"), HIVE_SAYS, ids=[
    f"{hive} of {a!r}, {b!r}" for hive, a, b, *_ in HIVE_SAYS])
def test_the_check_gives_what_hives_source_says(hive: str, a: object, b: object, given: object,
                                                source: str) -> None:
    ((found,),) = ran(f"SELECT {hive} AS x FROM ops.one", {"one": held({"a": a, "b": b})})
    assert is_same(found, given), f"{found!r}, but Hive gives {given!r}. {source}"


def test_the_third_opinion_gives_what_hives_source_says() -> None:
    columns, row = [], {}
    for number, (hive, a, b, *_) in enumerate(HIVE_SAYS):
        columns.append(re.sub(r"\b([ab])\b", rf"\g<1>{number}", hive) + f" AS x{number}")
        row |= {f"a{number}": a, f"b{number}": b}
    (found,) = ran(f"SELECT {', '.join(columns)} FROM ops.one", {"one": held(row)}, HIVE)
    wrong = [(hive, a, b, gives, given) for (hive, a, b, given, _), gives in
             zip(HIVE_SAYS, found, strict=True) if not is_same(gives, given)]
    assert wrong == []


def test_a_boolean_cast_to_text_is_written_in_capitals() -> None:
    table = held({"a": True}, {"a": False}, {"a": None})
    assert ran("SELECT CAST(a AS STRING) AS x FROM ops.one", {"one": table}) == [
        ("TRUE",), ("FALSE",), (None,)]


def test_a_division_by_zero_is_null_for_its_own_row_alone() -> None:
    rows = held({"a": 6, "b": 0}, {"a": 6, "b": 3}, {"a": 0, "b": 0})
    assert ran("SELECT a / b AS x FROM ops.one", {"one": rows}) == [(None,), (2.0,), (None,)]


# Keys held as text, and as numbers: Hive reads some of the first as one of the second.
TEXT_KEYS = ["7", "07", "7.0", " 7", "x", "1.5"]
NUMBER_KEYS = [7, 1.5, 8]


@pytest.mark.parametrize("text_first", [True, False])
@pytest.mark.parametrize("join", ["JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN"])
def test_a_joins_keys_compare_as_a_filter_compares_them(join: str, text_first: bool) -> None:
    lefts, rights = (TEXT_KEYS, NUMBER_KEYS) if text_first else (NUMBER_KEYS, TEXT_KEYS)
    both = held(*({"a": left, "b": right} for left in lefts for right in rights))
    kept = ran("SELECT a, b FROM ops.both WHERE a = b", {"both": both})
    joined = ran(f"SELECT l.a, r.b FROM ops.lefts AS l {join} ops.rights AS r ON l.a = r.b",
                 {"lefts": held(*({"a": left} for left in lefts)),
                  "rights": held(*({"b": right} for right in rights))})
    assert ("7", 7) in kept or (7, "7") in kept
    assert {row for row in joined if None not in row} == set(kept)


# --- Windows, against rows worked out by hand ------------------------------------------------

# Two groups and a blank one. In a, two rows tie on the day and one has none; v is text, some of
# it no number.
WINDOW_ROWS = held(
    {"id": 1, "g": "a", "d": "2026-01-02", "n": 5, "v": "5"},
    {"id": 2, "g": "a", "d": "2026-01-02", "n": 2.5, "v": "x"},
    {"id": 3, "g": "a", "d": "2026-01-03", "n": None, "v": None},
    {"id": 4, "g": "a", "d": None, "n": 1, "v": " 1 "},
    {"id": 5, "g": None, "d": "2026-01-01", "n": None, "v": "x"},
    {"id": 6, "g": None, "d": "2026-01-05", "n": 4, "v": "10"})
SO_FAR = "RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW"
# Each window, and what Hive gives for the rows 1 to 6: a blank first where the order goes up
# and last where it goes down, tied rows added together, and the blank group a group.
WINDOWS: dict[str, tuple[str, list[object]]] = {
    "a running total": (f"SUM(n) OVER (PARTITION BY g ORDER BY d {SO_FAR})",
                        [8.5, 8.5, 8.5, 1, None, 4]),
    "a running total, newest first": (
        f"SUM(n) OVER (PARTITION BY g ORDER BY d DESC {SO_FAR})", [7.5, 7.5, None, 8.5, 4, 4]),
    "a running total of every row": (f"SUM(n) OVER (ORDER BY d {SO_FAR})",
                                     [8.5, 8.5, 8.5, 1, 1, 12.5]),
    "a running total of text": (f"SUM(v) OVER (PARTITION BY g ORDER BY d {SO_FAR})",
                                [6.0, 6.0, 6.0, 1.0, None, 10.0]),
    "a rank": ("RANK() OVER (PARTITION BY g ORDER BY d DESC)", [2, 2, 1, 4, 2, 1]),
    "a rank, oldest first": ("RANK() OVER (PARTITION BY g ORDER BY d)", [2, 2, 4, 1, 1, 2]),
    "a rank of numbers": ("RANK() OVER (ORDER BY n DESC)", [1, 3, 5, 4, 5, 2]),
    "a rank of text, by its letters": ("RANK() OVER (ORDER BY v)", [4, 5, 1, 2, 5, 3]),
    "a row number, its ties settled": (
        "ROW_NUMBER() OVER (PARTITION BY g ORDER BY d DESC, id DESC)", [3, 2, 1, 4, 2, 1]),
    "a group's total": ("COALESCE(SUM(n) OVER (PARTITION BY g), 0)",
                        [8.5, 8.5, 8.5, 8.5, 4, 4]),
    "a group's average of text": ("AVG(v) OVER (PARTITION BY g)",
                                  [3.0, 3.0, 3.0, 3.0, 10.0, 10.0]),
}


@pytest.mark.parametrize("window", list(WINDOWS))
def test_a_window_gives_the_rows_worked_out_by_hand(window: str) -> None:
    hive, expected = WINDOWS[window]
    given = sorted(ran(f"SELECT id, {hive} AS x FROM ops.t", {"t": WINDOW_ROWS}))
    assert [row[1] for row in given] == expected


def test_a_window_adds_text_up_as_a_group_does() -> None:
    whole = ran("SELECT SUM(v) AS x, AVG(v) AS y FROM ops.t", {"t": WINDOW_ROWS})
    beside = ran("SELECT SUM(v) OVER () AS x, AVG(v) OVER () AS y FROM ops.t",
                 {"t": WINDOW_ROWS})
    assert set(beside) == set(whole)


# --- The differential: the page's answer, the check's executor and the third opinion ---------


@dataclass(frozen=True)
class Case:
    """One drawing: its pasted tables, the first the one it starts from, and its shapes. One
    that holds `formulas` gives a column for each, and each is a case of its own name."""

    name: str
    sources: dict[str, str]
    shapes: list[tuple[str, dict[str, object]]]
    formulas: tuple[str, ...] = ()


# Blanks, negatives, halves, decimals, mixed case, spaces, numbers as text, dates, TRUE/FALSE.
ROWS = ('id,n,m,d,h,w,t,u,z,dt,b,late\n'
        '1,5,2,1.25,2.5,10,Data,data,"12",2026-09-24,true,2026-09-24\n'
        '2,-7,3,-0.75,-2.5,-3,  Night  Load ,FINANCE,"7",2026-01-31,false,\n'
        '3,0,-4,0,0.5,4,abc,Abc,"-3",2026-12-01,true,2026-10-01\n'
        '4,,5,,1.5,7,,x,"012",2025-02-28,false,2025-01-01\n'
        '5,12,0,1.005,3.5,1,Zed,,"1.50",2026-09-24,true,\n')
OTHER = ('key,v,name,when\n1,10,Data,2026-09-24\n1,20,data,2026-09-25\n3,,ABC,\n'
         '9,-1.5,,2026-12-01\n,7,abc,2026-01-31\n')
GROUPS = ('g,k,v,t,z,dt,b\nA,1,10,beta,"9",2026-09-24,true\n'
          'a,1,2.5,Alpha,"10",2026-09-25,false\nA,2,,alpha,"2",,true\n,1,-4,,"03",2025-01-01,\n,2,0.5,Beta,"9",2026-01-01,true\n'
          'B,3,,,,,\nA,1,2.5,Zed,"1",2026-09-24,false\n')
FORMULAS = """
ABS([@n]) ABS([@d]) INT([@d]) INT([@n]) INT([@w]/3) INT(-0.5)
SQRT([@w]) SQRT([@n]) SQRT(ABS([@d]))
ROUND([@n],0) ROUND([@n],-1) ROUND([@d],1) ROUND([@d],2) ROUND([@h],0)
ROUND(2.5,0) ROUND(1.005,2) ROUND(1234.5,-2) ROUND([@n]/60,2) ROUND([@w]/8,2)
ROUND([@w]*1.15,1)
UPPER([@t]) LOWER([@u]) TRIM([@z]) TRIM([@u]) LEN([@t]) LEN([@z])
LEFT([@t],2) LEFT([@u]) LEFT([@z],2) LEFT([@u],99) LEFT([@dt],4)
RIGHT([@t],2) RIGHT([@z],2) RIGHT([@z],3) RIGHT([@u],5) RIGHT([@u],99) RIGHT([@dt],2)
MID([@t],2,2) MID([@z],2,2) MID([@u],1,1) MID([@u],99,2)
ISBLANK([@n]) ISBLANK([@t]) NOT([@b]) NOT(ISBLANK([@late]))
IF([@b],1,2) IF([@n]>0,"yes","no") IF([@t]="abc","yes","no") IF([@n]>0,[@m],[@d])
IF([@late]>[@dt],"yes","no") IF([@n]>0,1) IF([@n]="","blank","full")
IF([@t]="","blank","full") IF([@n]=0,1,[@n]) IF([@m]=0,0,[@n]/[@m])
IF([@n]>0,IF([@d]>1,"big","small"),"none") IF(ISBLANK([@t]),"none",[@t])
CONCAT([@z],"-",[@u]) CONCAT([@b],"-",[@z]) CONCATENATE([@t],[@id])
[@z]&"!" [@t]&"!" [@n]&"!" [@b]&"!" [@b]&"" TRUE&"" [@d]&"" [@w]/2&"" [@w]/3&""
"é"&"É" UPPER("straße")
-[@n] -[@w] [@n]% 50% +[@w] -2^2 2^3^2 2^-1
[@n]+[@m] [@n]-[@d] [@h]*[@m] [@n]*1.1 ([@n]+[@m])/2
[@w]/[@m] [@n]/[@d] [@h]/[@d] 1/3 [@w]/[@w]=1
[@w]^[@m] [@n]^[@m] [@h]^[@d] POWER([@h],0.5)
[@z]+1 [@n]*[@z] [@t]+1 [@t]/1
MOD([@n],[@m]) MOD([@n],3) MOD([@n],-3) MOD([@d],0.5) MOD(-7,3)
MIN([@n],[@m]) MIN([@n],[@m],[@d]) MIN([@dt],[@late])
MAX([@n],[@m]) MAX([@n],0) MAX([@n],0)/60 MAX([@dt],[@late])
[@n]=0 [@n]<>0 [@n]>0 [@n]<=0 [@d]<1 [@n]="12" [@w]<>"abc" [@z]=12 [@z]>5
[@t]="abc" [@u]<>"abc" [@t]<[@u] [@dt]=[@late] [@dt]<"2026-06-01" "a"<"B" "a"="A"
[@n]=[@n]
AND([@n]>0,[@d]<1) AND([@b],[@w]>3) AND([@w]>0) OR([@n]>0,[@t]="abc") OR(ISBLANK([@n]),[@b])
""".split()
AGGREGATES = ("List.Sum", "List.Max", "List.Min", "List.Average", "List.StandardDeviation")
JOINS = ("LeftOuter", "Inner", "RightOuter", "FullOuter", "LeftAnti", "RightAnti")


def new_column(name: str, formula: str) -> tuple[str, dict[str, object]]:
    return "new_column", {"name": name, "formula": formula}


def pick(*columns: str) -> tuple[str, dict[str, object]]:
    return "pick", {"columns": list(columns), "renames": {}}


def keep(column: str, comparison: str, value: str) -> tuple[str, dict[str, object]]:
    return keeping("all", with_value(column, comparison, value))


def group(key: str, aggregate: str, column: str) -> tuple[str, dict[str, object]]:
    return grouped([key], ("total", aggregate, column))


def join(kind: str, key: str, other_key: str, *columns: str) -> tuple[str, dict[str, object]]:
    return "join", {"other": "other", "keys": [key], "other_keys": [other_key], "kind": kind,
                    "columns": list(columns)}


COUNTS = grouped(["g"], ("runs", "Count rows", ""), ("kinds", "Count different values", "t"),
                 ("total", "List.Sum", "v"), ("most", "List.Max", "v"))


def differential_cases() -> list[Case]:
    """The cases of ticket 60's report that show each rule once or twice, not every pair."""
    one, two = {"rows": ROWS}, {"rows": ROWS, "other": OTHER}
    cases = [Case(f"formulas from {start}", one,
                  [new_column(f"x{number}", formula) for number, formula in enumerate(some)],
                  tuple(some))
             for start in range(0, len(FORMULAS), 8)
             for some in [FORMULAS[start:start + 8]]]
    for column, value in (("n", "0"), ("n", "4.5"), ("n", "abc"), ("t", "abc"), ("z", "7"),
                          ("dt", "2026-09-24")):
        cases += [Case(f"keep {column} {sign} {value}", one, [keep(column, sign, value)])
                  for sign in ("=", "<>", ">", "<=")]
    cases += [Case(f"{aggregate} of {column} by {key}", {"rows": GROUPS},
                   [group(key, aggregate, column)])
              for aggregate in AGGREGATES for key, column in (("g", "v"), ("k", "v"))]
    cases += [Case(f"{aggregate} of {column} by k", {"rows": GROUPS},
                   [group("k", aggregate, column)])
              for aggregate in ("List.Max", "List.Min") for column in ("t", "dt")]
    for kind in JOINS:
        cases += [
            Case(f"{kind} on {key} and {other}", two,
                 [join(kind, key, other, "key", "v", "name")])
            for key, other in (("id", "key"), ("n", "v"), ("t", "name"), ("z", "v"),
                               ("dt", "when"))]
        cases += [
            Case(f"{kind}, the other empty", {"rows": ROWS, "other": "key,v"},
                 [join(kind, "id", "key", "v")]),
            Case(f"{kind}, the start empty", {"rows": "id,t", "other": OTHER},
                 [join(kind, "id", "key", "v")]),
            Case(f"{kind}, then keep v > 0", two,
                 [join(kind, "id", "key", "v"), keep("v", ">", "0")])]
    stack = "stack", {"other": "other"}
    cases += [Case(f"stack {name}", {"rows": first, "other": other}, [stack])
              for name, first, other in (
                  ("alike", "a,b\n1,x\n2,\n", "a,b\n3,Y\n,z\n"),
                  ("whole and decimal", "a,b\n1,x\n", "a,b\n1.5,y\n"),
                  ("the first empty", "a,b", "a,b\n1,y\n"),
                  ("the other empty", "a,b\n1,y\n", "a,b"))]
    cases += [Case(f"an empty table, {shape[0]}", {"rows": "id,n,t"}, [shape])
              for shape in (keep("n", ">", "0"), group("id", "List.Sum", "n"),
                            new_column("x", "[@n]+1"), pick("n"))]
    either = keeping("any", with_column("n", ">", "m"), blank("late"))
    cases += [Case(f"keep n {sign} m", one, [keeping("all", with_column("n", sign, "m"))])
              for sign in ("=", "<>", ">", "<=")]
    cases += [
        Case("keep a blank", one, [keeping("all", blank("t"))]),
        Case("keep no blank", one, [keeping("all", blank("n", is_blank=False))]),
        Case("keep n > m or a blank late", one, [either]),
        Case("keep d < 2 and (n <> m or a blank n)", one, [keeping(
            "all", with_value("d", "<", "2"),
            inside(with_column("n", "<>", "m"), blank("n")))]),
        Case("counts and two totals by g", {"rows": GROUPS}, [COUNTS]),
        Case("counts of the whole table", {"rows": GROUPS},
             [("group", {**COUNTS[1], "keys": []})]),
        Case("counts, then a filter of two totals", {"rows": GROUPS},
             [COUNTS, keeping("any", with_column("runs", "=", "kinds"), blank("most"))])]
    cases += [
        Case("two filters", one, [keep("n", ">", "0"), keep("d", "<", "1")]),
        Case("a sum, then a filter", one,
             [group("t", "List.Sum", "n"), keep("total", ">", "0")]),
        Case("a left join, then [@v]+1", two,
             [join("LeftOuter", "id", "key", "v"), new_column("x", "[@v]+1")]),
        Case("a sum, then [@total]*2", {"rows": GROUPS},
             [group("g", "List.Sum", "v"), new_column("x", "[@total]*2")])]
    return cases


CASES = differential_cases()


@dataclass
class Compared:
    """What one case gave: the rows the Toolbox answers SQL Builder with, the check's rows
    and the third opinion's, or why a side has none."""

    answer: Rows
    check: Rows | str
    hive: Rows | str


def source_tables(book: Workbook, sources: Iterable[str]) -> dict[str, Held]:
    """Each source Table as a warehouse holds it: an empty one with no row."""
    tables = {}
    for sheet in book.sheets:
        for table in sheet.tables:
            if table.name not in sources:
                continue
            typed = [column for column in table.columns if column.kind == "typed"]
            rows = zip(*[column.cells for column in typed], strict=True)
            headers = [column.header for column in typed]
            tables[table.name.lower()] = Held(headers, [
                dict(zip(headers, row, strict=True)) for row in rows
                if any(value is not None for value in row)])
    return tables


def ran_or_why(hive: str, tables: dict[str, Held], functions: Functions) -> Rows | str:
    try:
        return ran(hive, tables, functions)
    except Exception as error:  # noqa: BLE001 - whatever stops the executor is the answer
        return f"{type(error).__name__}: {error}"


@pytest.fixture(scope="module")
def compared() -> dict[str, Compared]:
    """Every case of CASES, by its name or its formula's, drawn and saved,
    converted, answered as SQL Builder asks for it, and run both ways."""
    found = {}
    for case in CASES:
        file = run_work(Work(case.sources, case.shapes)).workbook
        book = read_workbook(file)
        hive = hive_texts(workbook_hive(book, database="ops"))["result"]
        tables = source_tables(book, case.sources)
        given = json.loads(answer(file, json.dumps({"database": "ops"})))["finals"]["result"]
        assert given["hive_text"] == hive, case.name
        check = ran_or_why(hive, tables, WORKBOOK_FUNCTIONS)
        # HIVE holds functions alone, so a drawing with no formula has one answer.
        formula = any(kind == "new_column" for kind, _ in case.shapes)
        hive_gives = ran_or_why(hive, tables, HIVE) if formula else check
        answered = [tuple(NOT_IN_JSON.get(str(value), value) for value in row)
                    for row in given["rows"]]
        if not case.formulas:
            found[case.name] = Compared(answered, check, hive_gives)
        for place, name in enumerate(case.formulas):
            column = place - len(case.formulas)
            found[name] = Compared(*(rows if isinstance(rows, str) else
                                     [(row[0], row[column]) for row in rows]
                                     for rows in (answered, check, hive_gives)))
    return found


# The numbers JSON has none for, by the text each is shown as.
NOT_IN_JSON = {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf}


def rows_match(one: Rows, other: Rows) -> bool:
    """Whether two sets of rows are the same, in any order."""
    left = list(other)
    for row in one:
        same = [given for given in left if len(row) == len(given) and all(
            is_same(a, b) for a, b in zip(row, given))]
        if not same:
            return False
        left.remove(same[0])
    return not left


def test_the_check_gives_the_rows_hive_gives(compared: dict[str, Compared]) -> None:
    stopped = {name: each.hive for name, each in compared.items() if isinstance(each.hive, str)}
    assert stopped == {}
    differs = {name: each.check for name, each in compared.items()
               if isinstance(each.check, str) or not rows_match(each.check, each.hive)}
    assert differs == {}


def test_the_builder_shows_the_rows_hive_gives(compared: dict[str, Compared]) -> None:
    differs = {name: (each.answer, each.hive) for name, each in compared.items()
               if isinstance(each.hive, str) or not rows_match(each.answer, each.hive)}
    assert differs == {}


# --- The converter reads the steps, not what stands in the Table they load -------------------

# The source every drawing below starts from. It holds no blank but in `gaps`, a number, and
# `note`, a text.
STARTS_FROM: list[list[object]] = [
    ["id", "n", "t", "dt", "gaps", "note", "next", "month_end", "proper", "year"],
    *([number, number + 4, text, day, gap, note, "=[@dt]+1", "=EOMONTH([@dt],0)",
       "=PROPER([@t])", "=YEAR([@dt])"]
      for number, text, day, gap, note in ((1, "ab", "2026-09-24", 3, "x"),
                                           (2, "cd", "2026-09-25", None, None)))]
OTHER_ROWS: list[list[object]] = [["id", "v", "name", "n"], [1, 10, "ana", 7],
                                  [2, 20, "ben", None]]
SOURCE = 'Source = Excel.CurrentWorkbook(){[Name="rows"]}[Content]'
SECOND = 'Other = Excel.CurrentWorkbook(){[Name="other"]}[Content]'
JOINED = ('Made = Table.ExpandTableColumn(Table.NestedJoin(Source, {{"id"}}, Other, {{"id"}}, '
          '"joined", JoinKind.{kind}), "joined", {{"v", "name"}})')


@dataclass(frozen=True)
class Made:
    """A Table a query makes: the query's steps after its sources, the Table's columns, a
    formula beside them, and the Hive that formula is, its columns' table left out."""

    step: str
    columns: tuple[str, ...]
    formula: str
    hive: str


def picking(*columns: str) -> str:
    listed = ", ".join(f'"{column}"' for column in columns)
    return f"Made = Table.SelectColumns(Source, {{{listed}}})"


MADE = {
    "a date a formula made": Made(picking("id", "next"), ("id", "next"), "=[@next]+1",
                                  "DATE_ADD(next, 1)"),
    "the end of a month": Made(picking("dt", "month_end"), ("dt", "month_end"),
                               "=[@month_end]-[@dt]", "DATEDIFF(month_end, dt)"),
    "a text a formula made": Made(picking("id", "proper"), ("id", "proper"),
                                  '=[@proper]&"!"', "CONCAT(proper, '!')"),
    "a number a formula made": Made(picking("id", "year"), ("id", "year"), "=[@year]+1",
                                    "year + 1"),
    "a source number with no blank": Made(picking("id", "n"), ("id", "n"), "=[@n]+1", "n + 1"),
    "a source number with a blank": Made(picking("id", "gaps"), ("id", "gaps"), "=[@gaps]+1",
                                         "COALESCE(gaps, 0) + 1"),
    "a source text with a blank": Made(picking("id", "note"), ("id", "note"), '=[@note]&"!"',
                                       "CONCAT(COALESCE(note, ''), '!')"),
    "a filter that keeps no row, a number": Made(
        "Made = Table.SelectRows(Source, each [n] > 100)", ("id", "n", "dt"), "=[@n]+1",
        "n + 1"),
    "a filter that keeps no row, a date": Made(
        "Made = Table.SelectRows(Source, each [n] > 100)", ("id", "n", "dt"), "=[@dt]+1",
        "DATE_ADD(dt, 1)"),
    "a renamed date": Made('Made = Table.RenameColumns(Source, {{"dt", "day"}})',
                           ("id", "n", "day"), "=[@day]+1", "DATE_ADD(day, 1)"),
    "a left join's number": Made(JOINED.format(kind="LeftOuter"), ("id", "v", "name"),
                                 "=[@v]+1", "COALESCE(v, 0) + 1"),
    "a left join's text": Made(JOINED.format(kind="LeftOuter"), ("id", "v", "name"),
                               '=[@name]&"!"', "CONCAT(COALESCE(name, ''), '!')"),
    "an inner join's number": Made(JOINED.format(kind="Inner"), ("id", "v", "name"),
                                   "=[@v]+1", "v + 1"),
    "a group's last day": Made(
        'Made = Table.Group(Source, {"id"}, {{"last", each List.Max([dt]), type any}})',
        ("id", "last"), "=[@last]+1", "DATE_ADD(last, 1)"),
    "a stack with a blank in the other Table": Made(
        'Made = Table.Combine({Table.SelectColumns(Source, {"id", "n"}), '
        'Table.SelectColumns(Other, {"id", "n"})})', ("id", "n"), "=[@n]+1",
        "COALESCE(n, 0) + 1"),
}
# What may stand in the Table the query loads: whatever the page or an old load left there.
STANDING: dict[str, list[object]] = {
    "blanks": [None, None], "numbers": [1, 2], "a number and a blank": [1, None],
    "words": ["one", "two"], "days": ["2026-01-01", "2026-01-02"], "truths": [True, False]}


def made_table(made: Made, label: bool) -> Workbook:
    """The workbook holding `made`, with two rows in the Table its query loads; with `label`,
    it says SQL Builder worked those rows out."""
    rows = [[*made.columns, "x"],
            *[[None] * len(made.columns) + [made.formula] for _ in range(2)]]
    m = f"let\n    {SOURCE},\n    {SECOND},\n    {made.step}\nin\n    Made"
    cells = (("Notes", "A1", WORKED_OUT_LABEL + "made"),) if label else ()
    return workbook({"rows": STARTS_FROM, "other": OTHER_ROWS, "made": rows}, cells=cells,
                    queries=(("made", m),))


def hive_of(book: Workbook, final: str) -> str:
    """A final's Hive, its sources in ops."""
    converted = workbook_hive(book, database="ops")
    assert final in converted.finals, [note.text for note in converted.notes]
    return hive_texts(converted)[final]


def nodes(tree: object, *kinds: str) -> list[object]:
    """Each part of a query of `kinds`, such as "column", as sqlglot names a kind."""
    return [node for node in tree.walk() if node.key in kinds]


def column_of(hive: str, name: str) -> str:
    """The Hive of one column a query gives, each column it reads without its table."""
    (tree,) = read_hive(hive)
    (given,) = [output for output in tree.expressions if output.alias_or_name == name]
    given = given.unalias().copy()
    for column in nodes(given, "column"):
        column.set("table", None)
    return sql_text(given)


def expression(hive: str) -> str:
    """An expression as sqlglot writes it, so two ways of writing the same one are equal."""
    return column_of(f"SELECT {hive} AS x", "x")


@pytest.mark.parametrize("label", [True, False], ids=["the page's rows", "any query's rows"])
@pytest.mark.parametrize("made", MADE.values(), ids=MADE)
def test_what_stands_in_a_table_a_query_loads_never_changes_its_hive(made: Made, label: bool
                                                                     ) -> None:
    book = made_table(made, label)
    (table,) = [table for sheet in book.sheets for table in sheet.tables
                if table.name == "made"]
    for name, standing in STANDING.items():
        for column in table.columns[:-1]:
            column.cells, column.stored = list(standing), list(standing)
        hive = hive_of(book, "made")
        assert column_of(hive, "x") == expression(made.hive), f"{name} standing in it"


def test_a_table_a_query_makes_from_another_querys_table_reads_the_steps_of_both() -> None:
    first = f"let\n    {SOURCE},\n    {picking('id', 'next')}\nin\n    Made"
    second = ('let\n    Source = Excel.CurrentWorkbook(){[Name="first"]}[Content],\n'
              '    Made = Table.SelectRows(Source, each [id] > 0)\nin\n    Made')
    book = workbook({"rows": STARTS_FROM, "first": [["id", "next"], [None, None]],
                     "last": [["id", "next", "x"], [None, None, "=[@next]+1"]]},
                    queries=(("first", first), ("last", second)))
    assert column_of(hive_of(book, "last"), "x") == expression("DATE_ADD(next, 1)")


# A database's table joined to the source Table, so a query's columns come from both.
BOTH = ('let\n    Source = Excel.CurrentWorkbook(){[Name="rows"]}[Content],\n'
        '    Warehouse = Sql.Database("dwh01", "ops"),\n'
        '    Runs = Warehouse{[Schema = "ops", Item = "run_log"]}[Data],\n'
        '    Log = Table.SelectColumns(Runs, {"id", "mins"}),\n'
        '    Made = Table.ExpandTableColumn(Table.NestedJoin(Source, {"id"}, Log, {"id"}, '
        '"joined", JoinKind.Inner), "joined", {"mins"})\nin\n    Made')
STARTS = ["id", "n", "t", "dt", "gaps", "note", "next", "month_end", "proper", "year"]


@pytest.mark.parametrize("standing", STANDING.values(), ids=STANDING)
@pytest.mark.parametrize(("formula", "hive"), [
    ("=[@next]+1", "DATE_ADD(next, 1)"), ("=[@n]+1", "n + 1"),
    ("=[@gaps]+1", "COALESCE(gaps, 0) + 1")])
def test_a_source_column_beside_a_databases_is_still_read_from_the_steps(
        formula: str, hive: str, standing: list[object]) -> None:
    made = [[*STARTS, "mins", "x"], *([value] * 11 + [formula] for value in standing)]
    book = workbook({"rows": STARTS_FROM, "made": made}, queries=(("made", BOTH),))
    assert column_of(hive_of(book, "made"), "x") == expression(hive)


@pytest.mark.parametrize(("mins", "hive"), [
    ([1, 2], "mins + 1"), ([1, None], "COALESCE(mins, 0) + 1"),
    (["2026-01-01", "2026-01-02"], "DATE_ADD(mins, 1)")])
def test_a_databases_column_is_read_from_its_last_load(mins: list[object], hive: str) -> None:
    made = [[*STARTS, "mins", "x"], *([None] * 10 + [value, "=[@mins]+1"] for value in mins)]
    book = workbook({"rows": STARTS_FROM, "made": made}, queries=(("made", BOTH),))
    assert column_of(hive_of(book, "made"), "x") == expression(hive)


@pytest.mark.parametrize("ids", [[1, 2], [1, 1]], ids=["apart", "repeated"])
def test_a_total_beside_each_row_of_a_querys_table_is_marked_whatever_stands_in_it(
        ids: list[int]) -> None:
    formula = '=SUMIFS([n],[dt],">="&[@dt],[id],"<>"&[@id])'
    m = f"let\n    {SOURCE},\n    {picking('id', 'n', 'dt')}\nin\n    Made"
    rows = [["id", "n", "dt", "x"], *([each, 1, "2026-01-01", formula] for each in ids)]
    book = workbook({"rows": STARTS_FROM, "made": rows}, queries=(("made", m),))
    notes = [note for note in workbook_hive(book, database="ops").notes if note.rule == "I1"]
    assert [note.kind for note in notes] == [MARK]
    assert "right only where no two rows" in notes[0].text


# --- An empty source Table is empty ----------------------------------------------------------


@pytest.mark.parametrize(("formula", "hive"), [
    ("=[@n]+1", "n + 1"), ('=[@t]&"!"', "CONCAT(t, '!')"), ("=ROUND([@n],1)", "ROUND(n, 1)")])
def test_an_empty_tables_one_blank_row_is_no_blank_to_convert(formula: str, hive: str) -> None:
    book = workbook({"rows": [["id", "n", "t", "x"], [None, None, None, formula]]})
    assert column_of(hive_of(book, "rows"), "x") == expression(hive)
    assert [note for note in workbook_hive(book).notes if note.rule == "M1"] == []


def test_the_check_runs_an_empty_table_as_no_row() -> None:
    book = workbook({"rows": [["id", "n", "x"], [None, None, "=ISBLANK([@n])"]],
                     "other": [["id", "v", "x"], [1, None, "=ISBLANK([@v])"]]})
    tables = {table.name: table for sheet in book.sheets for table in sheet.tables}
    # What Excel stores: TRUE beside each blank cell, one of them in no row at all.
    for name in ("rows", "other"):
        tables[name].columns[-1].stored = [True]
    # The second Table has a row, one of its cells blank, so it is no empty one.
    finals = {name: FinalHive(name, name, hive_of(book, name)) for name in ("rows", "other")}
    found = {each.final.final: each for each in
             check_workbook(book, "book.xlsx", list(finals.values()), "ops").finals}
    assert said(found["other"]) == (3, [], "")
    assert said(found["rows"])[:2] == (0, [])
    assert "holds no Table" not in found["rows"].not_checked


def said(checked: CheckedFinal) -> tuple[int, list[str], str]:
    return checked.compared, checked.differences, checked.not_checked


# --- RIGHT, LEFT, MID, TRIM, AND and OR are Excel's ------------------------------------------


def formula_of(formula: str, *rows: dict[str, object]) -> tuple[Rows, str, list[Note]]:
    """A formula beside a Table of `rows`: what its Hive gives, as Hive 3.1.3 runs it; the
    Hive of its column; and the notes on it."""
    columns = list(rows[0])
    book = workbook({"rows": [[*columns, "x"], *([*row.values(), formula] for row in rows)]})
    hive = hive_of(book, "rows")
    notes = [note for note in workbook_hive(book, database="ops").notes
             if note.where == "rows[x]"]
    given = [row[-1:] for row in ran(hive, {"rows": Held(columns, list(rows))}, HIVE)]
    return given, column_of(hive, "x"), notes


TEXTS = ("data", "ab", "x", "a longer text")


@pytest.mark.parametrize("count", [0, 1, 2, 3, 4, 99])
def test_right_gives_the_whole_of_a_shorter_text_and_none_of_it_for_0(count: int) -> None:
    given, _, _ = formula_of(f"=RIGHT([@t],{count})", *({"t": text} for text in TEXTS))
    assert given == [(text[-count:] if count else "",) for text in TEXTS]


def test_right_of_a_blank_is_empty_text_and_of_a_number_its_last_digits() -> None:
    given, _, _ = formula_of("=RIGHT([@t],3)", {"t": "data"}, {"t": None})
    assert given == [("ata",), ("",)]
    given, _, _ = formula_of("=RIGHT([@n],3)", {"n": 12345}, {"n": 7})
    assert given == [("345",), ("7",)]


def test_right_takes_its_count_from_a_column() -> None:
    given, _, _ = formula_of("=RIGHT([@t],[@n])", {"t": "data", "n": 2}, {"t": "ab", "n": 5},
                             {"t": "abc", "n": 0})
    assert given == [("ta",), ("ab",), ("",)]


def test_right_with_a_constant_count_writes_its_text_once() -> None:
    _, hive, _ = formula_of("=RIGHT([@t],3)", *({"t": text} for text in TEXTS))
    (tree,) = read_hive(f"SELECT {hive}")
    assert len(nodes(tree, "column")) == 1, hive


def test_text_end_gives_the_whole_of_a_shorter_text() -> None:
    rows = [["id", "t"], [1, "data"], [2, "ab"]]
    m = ('let\n    Source = Excel.CurrentWorkbook(){[Name="rows"]}[Content],\n    Made = '
         'Table.AddColumn(Source, "x", each Text.End([t], 3))\nin\n    Made')
    book = workbook({"rows": rows, "made": [["id", "t", "x"], [None, None, None]]},
                    queries=(("made", m),))
    tables = {"rows": held({"id": 1, "t": "data"}, {"id": 2, "t": "ab"})}
    given = ran(hive_of(book, "made"), tables, HIVE)
    assert [row[-1] for row in given] == ["ata", "ab"]


@pytest.mark.parametrize("formula", ["LEFT([@t],-1)", "RIGHT([@t],-1)", "MID([@t],0,2)",
                                     "MID([@t],-1,2)", "MID([@t],2,-1)"])
def test_a_place_excel_gives_an_error_for_is_null_or_marked(formula: str) -> None:
    given, hive, notes = formula_of(f"={formula}", {"t": "data"}, {"t": "ab"})
    marked = [note for note in notes if note.kind in (MARK, REFUSED)]
    assert given == [(None,), (None,)] or marked, hive


def test_trim_joins_the_spaces_inside_a_text_where_the_rows_hold_two_together() -> None:
    given, _, _ = formula_of("=TRIM([@t])", {"t": "  Night  Load "}, {"t": "a   b c"},
                             {"t": "plain"})
    assert given == [("Night Load",), ("a b c",), ("plain",)]


def test_trim_with_no_two_spaces_together_is_hives_marked() -> None:
    given, hive, notes = formula_of("=TRIM([@t])", {"t": " Night Load "}, {"t": "plain"})
    assert given == [("Night Load",), ("plain",)]
    assert hive == expression("TRIM(t)")
    assert [note.kind for note in notes if "TRIM" in note.text] == [MARK]


@pytest.mark.parametrize(("formula", "excel"), [
    ("AND([@n])", [True, False]), ("OR([@n])", [True, False]),
    ("AND([@id]>1,[@n])", [False, False]), ("OR([@id]>1,[@n])", [True, True]),
    ('IF(AND([@n],[@id]>0),"yes","no")', ["yes", "no"])])
def test_and_or_or_of_a_number_is_a_comparison_with_0_or_refused(formula: str,
                                                                excel: list[object]) -> None:
    given, hive, notes = formula_of(f"={formula}", {"id": 1, "n": 5}, {"id": 2, "n": 0})
    if any(note.kind == REFUSED for note in notes):
        return
    conditions = [side for tree in read_hive(f"SELECT {hive}")
                  for node in nodes(tree, "and", "or")
                  for side in (node.this.unnest(), node.expression.unnest())]
    assert not any(side.key == "column" for side in conditions), hive
    assert [row[0] for row in given] == excel
    assert [type(row[0]) for row in given] == [type(value) for value in excel]


# --- Names that break a query ----------------------------------------------------------------


@pytest.mark.parametrize("name", ["each", "in", "type", "let", "2024_jobs"])
def test_a_table_named_as_m_reads_a_word_converts_or_is_refused_by_name(name: str) -> None:
    m = (f'let\n    {SOURCE},\n    {name} = Excel.CurrentWorkbook(){{[Name="{name}"]}}'
         f'[Content],\n    Made = Table.ExpandTableColumn(Table.NestedJoin(Source, {{"id"}}, '
         f'{name}, {{"id"}}, "joined", JoinKind.LeftOuter), "joined", {{"v"}})\nin\n    Made')
    book = workbook({"rows": [["id", "n"], [1, 5]], name: [["id", "v"], [1, 2]],
                     "made": [["id", "n", "v"], [1, 5, 2]]}, queries=(("made", m),))
    converted = workbook_hive(book, database="ops")
    if "made" in converted.finals:
        (tree,) = read_hive(hive_texts(converted)["made"])
        assert name in {table.name for table in nodes(tree, "table")}
    else:
        refused = [note.text for note in converted.notes if note.kind == REFUSED]
        assert any(f"Table {name}" in text for text in refused), refused


# --- Random chains of steps, against an evaluator apart from the Toolbox's --------------------

CHAINS = 200
# How many chains share a workbook, each its own query and Table, as saving one is slow.
CHAINS_IN_A_BOOK = 25


def chain_book(chains: dict[str, Chain]) -> Workbook:
    """A workbook of several chains, each a query and the Table it loads, by its name. What the
    query loads is blank, so no Hive can come from it."""
    made_columns = [formula for formula, _ in CHAIN_COLUMNS.values()]
    tables = {"rows": [[*TYPED_ROWS[0], *CHAIN_COLUMNS],
                       *([*row.values(), *made_columns] for row in TYPED_ROWS)],
              "other": [list(CHAIN_OTHER[0]), *(list(row.values()) for row in CHAIN_OTHER)]}
    for name, chain in chains.items():
        columns = list(chain.rows[0])
        formulas = [formula.text for formula in chain.formulas]
        tables[name] = [[*columns, *(f"x{number}" for number in range(len(formulas)))],
                        *([None] * len(columns) + formulas for _ in range(2))]
    return workbook(tables, queries=tuple(
        (name, chain.query()) for name, chain in chains.items()))


@pytest.fixture(scope="module")
def chain_hives() -> dict[int, str]:
    """The Hive of each random chain, by its seed, "" where there is none. It is written without
    the snapshot's recorder, which holds what a user sees, never a random query."""
    hives = {}
    for first in range(0, CHAINS, CHAINS_IN_A_BOOK):
        seeds = range(first, min(first + CHAINS_IN_A_BOOK, CHAINS))
        book = chain_book({f"chain_{seed}": random_chain(seed) for seed in seeds})
        given = workbook_hive(book, database="ops")
        for seed in seeds:
            tree = given.finals.get(f"chain_{seed}")
            hives[seed] = "" if tree is None else inspect.unwrap(sql_text)(tree)
    return hives


def is_excels(given: Rows, excel: Rows) -> bool:
    """Whether the rows are Excel's in any order, a blank and an empty text the same."""
    def as_blank(rows: Rows) -> Rows:
        return [tuple(None if value == "" else value for value in row) for row in rows]
    return len(given) == len(excel) and rows_match(as_blank(given), as_blank(excel))


@pytest.mark.parametrize("seed", range(CHAINS))
def test_a_random_chain_gives_excels_rows(seed: int, chain_hives: dict[int, str]) -> None:
    chain, hive = random_chain(seed), chain_hives[seed]
    assert hive, f"no Hive for\n{chain.query()}"
    given = ran(hive, {"rows": held(*TYPED_ROWS), "other": held(*CHAIN_OTHER)}, HIVE)
    excel = chain.excels_rows()
    shown = "\n".join([chain.query(), *(each.text for each in chain.formulas), hive])
    assert is_excels(given, excel), f"{shown}\nExcel {excel}\nHive  {given}"


def test_the_random_chains_hold_what_broke_the_converter() -> None:
    chains = [random_chain(seed) for seed in range(CHAINS)]
    queries = "\n".join(chain.query() for chain in chains)
    assert [kind for kind in JOIN_KINDS if f"JoinKind.{kind})" not in queries] == []
    values = [value for chain in chains for row in chain.rows for value in row.values()]
    assert {None, "", "2026-09-24"} <= set(values)
    assert " / 4" in queries
    assert any("/[@" in each.text for chain in chains for each in chain.formulas)


# --- The Copilot files teach what the converter writes ---------------------------------------


def taught(rule: str, file: str) -> str:
    """One rule of a Copilot file, such as F5 of file 11, on one line."""
    text = (ROOT / "copilot" / file).read_text(encoding="utf-8")
    found = re.search(rf"^- \*\*{rule}\*\*.*?(?=^- |^#|\Z)", text, re.DOTALL | re.MULTILINE)
    assert found, rule
    return " ".join(found[0].split())


def test_copilot_file_11_teaches_right_and_trim_as_the_converter_writes_them() -> None:
    _, right, _ = formula_of("=RIGHT([@x_],3)", *({"x_": text} for text in TEXTS))
    text = taught("F5", "11_excel_formula_workbooks.txt")
    as_the_file_writes_it = right.replace("SUBSTRING(", "SUBSTR(").replace("x_", "x")
    assert as_the_file_writes_it.replace("3", "n") in text
    assert "SUBSTR(x, -n)" not in text
    assert "TRIM(" in text


def test_copilot_file_12_no_longer_teaches_the_end_of_a_text_that_loses_a_short_one() -> None:
    text = (ROOT / "copilot" / "12_excel_power_query.txt").read_text(encoding="utf-8")
    assert "Text.End(" in text
    assert "SUBSTR(a, -b)" not in text
