"""Random chains of steps, each with the rows Excel gives (Toolbox 9, ticket 62).

`random_chain(seed)` draws a query over the Table `rows`, one to six steps, and formulas beside
the Table it loads. Each step and formula is held twice: as M or Excel writes it, and as Python
that works it out on the rows. That Python is the evaluator, and it reads nothing of the
Toolbox's: a step or formula is drawn by what each column really holds, so each is one Excel
gives a value for, never an error. A blank is None and an empty text is "", kept apart, since M
and COUNT tell them apart. `test_one_copy.py` holds the converter's Hive to it.
"""

from __future__ import annotations

import datetime
import random
from collections.abc import Callable
from dataclasses import dataclass

Row = dict[str, object]
Rows = list[Row]

NUMBERS, TEXTS, DATES, TRUTHS = "numbers", "texts", "dates", "truths"
JOIN_KINDS = ("LeftOuter", "Inner", "RightOuter", "FullOuter", "LeftAnti", "RightAnti")


@dataclass(frozen=True)
class Step:
    """A query's step: its M, `{before}` the step before it, and its rows from that one's."""

    m: str
    work: Callable[[Rows], Rows]


@dataclass(frozen=True)
class Formula:
    """A formula column as Excel writes it, and its value for a row, of all its Table's."""

    text: str
    work: Callable[[Row, Rows], object]


@dataclass(frozen=True)
class Chain:
    """A query's steps, the formulas beside the Table it loads, and that Table's rows, the
    formulas' values left out."""

    steps: list[Step]
    formulas: list[Formula]
    rows: Rows

    def query(self) -> str:
        """The query as M."""
        lines = ['Source = Excel.CurrentWorkbook(){[Name="rows"]}[Content]',
                 'Other = Excel.CurrentWorkbook(){[Name="other"]}[Content]']
        before = "Source"
        for number, step in enumerate(self.steps):
            lines.append(f"S{number} = {step.m.replace('{before}', before)}")
            before = f"S{number}"
        return "let\n    " + ",\n    ".join(lines) + f"\nin\n    {before}"

    def excels_rows(self) -> list[tuple[object, ...]]:
        """The rows Excel shows, each formula's value after the query's columns."""
        return [(*row.values(), *(formula.work(row, self.rows) for formula in self.formulas))
                for row in self.rows]


# --- The Tables every chain starts from ------------------------------------------------------

TYPED = ["id", "n", "m", "t", "dt", "b", "gap", "note", "late"]
TYPED_ROWS: Rows = [dict(zip(TYPED, row, strict=True)) for row in (
    [1, 5, 2, "ab", "2026-09-24", True, 3, "x", "2026-09-30"],
    [2, -7, 3, "data", "2026-01-31", False, None, None, None],
    [3, 0, 4, "Abc", "2026-12-01", True, 4, "yes", "2026-12-05"],
    [4, 12, 5, "zed", "2025-02-28", False, 1, "a b", "2025-03-01"])]
OTHER_ROWS: Rows = [
    {"id": 1, "v": 10, "name": "ana", "day": "2026-02-01", "flag": True},
    {"id": 2, "v": 20, "name": "ben", "day": "2026-02-02", "flag": False},
    {"id": 5, "v": 50, "name": "cy", "day": "2026-02-05", "flag": True}]


def day_after(day: object, days: int = 1) -> str:
    return (datetime.date.fromisoformat(str(day)) + datetime.timedelta(days)).isoformat()


def looked_up(row: Row) -> object:
    return next((other["day"] for other in OTHER_ROWS if other["id"] == row["id"]), "")


# Each formula column of the Table rows: its formula, and its value from a row's typed cells.
MADE: dict[str, tuple[str, Callable[[Row], object]]] = {
    "hours": ("=[@n]/60", lambda row: row["n"] / 60),
    "share": ("=[@n]/[@m]", lambda row: row["n"] / row["m"]),
    "next": ("=[@dt]+1", lambda row: day_after(row["dt"])),
    "late_or_dt": ('=IF([@late]="",[@dt],[@late])', lambda row: row["late"] or row["dt"]),
    "last": ("=MAX([@dt],[@late])", lambda row: max(row["dt"], row["late"] or "")),
    "done": ('=IF([@b],[@dt],"")', lambda row: row["dt"] if row["b"] else ""),
    "positive": ('=IF([@n]>0,[@n],"")', lambda row: row["n"] if row["n"] > 0 else ""),
    "seen": ('=IFERROR(XLOOKUP([@id],other[id],other[day]),"")', looked_up),
    "big": ("=[@n]>0", lambda row: row["n"] > 0),
    "tag": ('=[@t]&"-"&[@m]', lambda row: f"{row['t']}-{row['m']}")}
SOURCE_ROWS: Rows = [{**row, **{name: work(row) for name, (_, work) in MADE.items()}}
                     for row in TYPED_ROWS]


# --- What a column really holds --------------------------------------------------------------


def values_of(rows: Rows, column: str) -> list[object]:
    return [row[column] for row in rows]


def has_blank(rows: Rows, column: str) -> bool:
    return None in values_of(rows, column)


def has_empty_text(rows: Rows, column: str) -> bool:
    return "" in values_of(rows, column)


def is_date(value: object) -> bool:
    return isinstance(value, str) and len(value) == 10 and value[4] == value[7] == "-"


def kind_of(rows: Rows, column: str) -> str:
    """What a column holds beside its blanks and empty texts; "" where it holds no more."""
    values = [value for value in values_of(rows, column) if value not in (None, "")]
    if not values:
        return ""
    if all(isinstance(value, bool) for value in values):
        return TRUTHS
    if all(isinstance(value, (int, float)) for value in values):
        return NUMBERS
    return DATES if all(is_date(value) for value in values) else TEXTS


def is_full(rows: Rows, column: str) -> bool:
    """Whether a column has neither a blank nor an empty text."""
    return not has_blank(rows, column) and not has_empty_text(rows, column)


# --- Steps -----------------------------------------------------------------------------------


def in_m(value: object) -> str:
    if value is None or isinstance(value, bool):
        return {None: "null", True: "true", False: "false"}[value]
    return f'"{value}"' if isinstance(value, str) else str(value)


def listed(columns: list[str]) -> str:
    return "{" + ", ".join(f'"{column}"' for column in columns) + "}"


def picked(columns: list[str]) -> Step:
    return Step(f"Table.SelectColumns({{before}}, {listed(columns)})",
                lambda rows: [{column: row[column] for column in columns} for row in rows])


def renamed(column: str, name: str) -> Step:
    return Step(f'Table.RenameColumns({{before}}, {{{{"{column}", "{name}"}}}})',
                lambda rows: [{name if each == column else each: value
                               for each, value in row.items()} for row in rows])


def kept(condition: str, keeps: Callable[[Row], bool]) -> Step:
    return Step(f"Table.SelectRows({{before}}, each {condition})",
                lambda rows: [row for row in rows if keeps(row)])


def added(name: str, expression: str, work: Callable[[Row], object]) -> Step:
    return Step(f'Table.AddColumn({{before}}, "{name}", each {expression})',
                lambda rows: [{**row, name: work(row)} for row in rows])


def blanks_replaced(column: str, value: object) -> Step:
    return Step(f"Table.ReplaceValue({{before}}, null, {in_m(value)}, Replacer.ReplaceValue, "
                f'{{"{column}"}})',
                lambda rows: [{**row, column: value if row[column] is None else row[column]}
                              for row in rows])


def distinct() -> Step:
    return Step("Table.Distinct({before})", lambda rows: [
        dict(row) for row in dict.fromkeys(tuple(row.items()) for row in rows)])


def joined(kind: str, columns: list[str]) -> Step:
    """Other joined by id, its `columns` added; an anti join keeps one side's rows alone."""
    def work(rows: Rows) -> Rows:
        no_left = dict.fromkeys(rows[0])
        no_other = dict.fromkeys(columns)
        pairs = [(row, other) for row in rows for other in OTHER_ROWS
                 if row["id"] == other["id"]]
        found = []
        if not kind.endswith("Anti"):
            found += [{**row, **{column: other[column] for column in columns}}
                      for row, other in pairs]
        ids = {row["id"] for row, _ in pairs}
        if kind in ("LeftOuter", "FullOuter", "LeftAnti"):
            found += [{**row, **no_other} for row in rows if row["id"] not in ids]
        if kind in ("RightOuter", "FullOuter", "RightAnti"):
            found += [{**no_left, **{column: other[column] for column in columns}}
                      for other in OTHER_ROWS if other["id"] not in ids]
        return found
    return Step('Table.ExpandTableColumn(Table.NestedJoin({before}, {"id"}, Other, {"id"}, '
                f'"joined", JoinKind.{kind}), "joined", {listed(columns)})', work)


TOTALS: dict[str, Callable[[list[float]], float]] = {
    "Sum": sum, "Max": max, "Min": min, "Average": lambda values: sum(values) / len(values)}


def grouped(key: str, name: str, total: str, column: str) -> Step:
    """A row for each value of `key`: how many rows it has, and a total of a column's values,
    its blanks left out."""
    def work(rows: Rows) -> Rows:
        groups: dict[object, Rows] = {}
        for row in rows:
            groups.setdefault(row[key], []).append(row)
        found = []
        for value, members in groups.items():
            values = [row[column] for row in members if row[column] is not None]
            found.append({key: value, name: TOTALS[total](values) if values else None,
                          f"{name}_rows": len(members)})
        return found
    return Step(f'Table.Group({{before}}, {{"{key}"}}, {{{{"{name}", each '
                f'List.{total}([{column}]), type any}}, {{"{name}_rows", each '
                'Table.RowCount(_), Int64.Type}})', work)


def value_for_blanks(kind: str) -> object:
    """What a step puts in place of a column's blanks, by what the column holds."""
    if kind == NUMBERS:
        return 0
    if kind == TEXTS:
        return "none"
    if kind == TRUTHS:
        return False
    return ""


def steps_of_a_column(rows: Rows, column: str, name: str) -> list[Step]:
    """The steps that filter by a column, or add one named `name` from it, by what it holds."""
    kind, cell = kind_of(rows, column), f"[{column}]"
    blank, empty = has_blank(rows, column), has_empty_text(rows, column)
    steps = []
    if blank and not empty:
        steps.append(kept(f"{cell} <> null", lambda row: row[column] is not None))
        steps.append(blanks_replaced(column, value_for_blanks(kind)))
    if empty and not blank:
        steps.append(kept(f'{cell} <> ""', lambda row: row[column] != ""))
    if kind == NUMBERS and not blank and not empty:
        steps.append(kept(f"{cell} > 1", lambda row: row[column] > 1))
    if kind == NUMBERS and not empty:
        steps.append(added(name, f"{cell} * 2", lambda row: (
            None if row[column] is None else row[column] * 2)))
        steps.append(added(name, f"{cell} / 4", lambda row: (
            None if row[column] is None else row[column] / 4)))
        steps.append(added(name, f"if {cell} = null then 0 else {cell}", lambda row: (
            0 if row[column] is None else row[column])))
    if kind == TEXTS and not empty:
        steps.append(added(name, f"Text.Upper({cell})", lambda row: (
            None if row[column] is None else row[column].upper())))
    return steps


def step_drawn(draw: random.Random, rows: Rows, name: str) -> Step | None:
    """A step that these rows can take, or None where the one drawn can't be."""
    columns = list(rows[0])
    column = draw.choice(columns)
    drawn = draw.choice(["pick", "rename", "column", "column", "column", "join", "join",
                         "group", "distinct"])
    if drawn == "pick":
        return picked(draw.sample(columns, draw.randint(max(1, len(columns) - 2),
                                                        len(columns))))
    if drawn == "rename":
        return renamed(column, name)
    if drawn == "column":
        steps = steps_of_a_column(rows, column, name)
        return draw.choice(steps) if steps else None
    if drawn == "join":
        return join_drawn(draw, rows)
    # A blank and an empty text are one group or two by the reader, so neither is grouped by.
    told_apart = [each for each in columns
                  if not (has_blank(rows, each) and has_empty_text(rows, each))]
    if drawn == "distinct":
        return distinct() if told_apart == columns else None
    return group_drawn(draw, rows, name, told_apart)


def join_drawn(draw: random.Random, rows: Rows) -> Step | None:
    """A join by id, once in a chain, where every row has one."""
    if "id" not in rows[0] or not is_full(rows, "id") or set(rows[0]) & set(OTHER_ROWS[0]) != {
            "id"}:
        return None
    return joined(draw.choice(JOIN_KINDS), draw.sample(["v", "name", "day", "flag"], 2))


def group_drawn(draw: random.Random, rows: Rows, name: str, keys: list[str]) -> Step | None:
    column = draw.choice(list(rows[0]))
    keys = [key for key in keys if key != column]
    kind = kind_of(rows, column)
    if not keys or kind not in (NUMBERS, DATES) or has_empty_text(rows, column):
        return None
    total = draw.choice(list(TOTALS) if kind == NUMBERS else ["Max", "Min"])
    return grouped(draw.choice(keys), name, total, column)


# --- Formulas --------------------------------------------------------------------------------


def formulas_of_a_column(rows: Rows, column: str) -> list[Formula]:
    """The formulas of one column Excel gives a value for in every row, by what it holds."""
    kind, cell = kind_of(rows, column), f"[@{column}]"
    blank, empty = has_blank(rows, column), has_empty_text(rows, column)
    formulas = [Formula(f'=IF({cell}="","none","some")', lambda row, _: (
        "none" if row[column] in (None, "") else "some"))]
    if kind == NUMBERS:
        formulas.append(Formula(f"=COUNT([{column}])", lambda _, every: sum(
            each[column] not in (None, "") for each in every)))
    if kind == NUMBERS and not empty:
        formulas += [
            Formula(f"={cell}*2+1", lambda row, _: (row[column] or 0) * 2 + 1),
            Formula(f"={cell}/4", lambda row, _: (row[column] or 0) / 4),
            Formula(f'=IF({cell},"yes","no")', lambda row, _: "yes" if row[column] else "no"),
            Formula(f"=AND({cell}>-99,{cell})", lambda row, _: row[column] != 0)]
    if kind == DATES:
        formulas.append(Formula(f'=IF({cell}="","none",{cell}+1)', lambda row, _: (
            day_after(row[column]) if row[column] else "none")))
        if not empty:
            formulas.append(Formula(f'=IF({cell},"yes","no")', lambda row, _: (
                "yes" if row[column] else "no")))
        if not blank and not empty:
            formulas.append(Formula(f"={cell}+1", lambda row, _: day_after(row[column])))
    if kind == TEXTS:
        formulas += [
            Formula(f'={cell}&"!"', lambda row, _: f"{row[column] or ''}!"),
            Formula(f"=RIGHT({cell},3)", lambda row, _: (row[column] or "")[-3:]),
            Formula(f'=TRIM("a "&{cell}&" z")', lambda row, _: " ".join(
                f"a {row[column] or ''} z".split()))]
    if kind == TRUTHS and not empty:
        formulas.append(Formula(f"=IF({cell},1,0)", lambda row, _: int(bool(row[column]))))
    return formulas


def formulas_of_two(rows: Rows, one: str, other: str) -> list[Formula]:
    """The formulas of two columns of one kind: MIN and MAX, a blank left out; the days between
    two dates; and a division by a column with no 0."""
    kinds = {kind_of(rows, one), kind_of(rows, other)}
    if one == other or has_empty_text(rows, one) or has_empty_text(rows, other):
        return []
    formulas = []
    if kinds == {NUMBERS}:
        for name, pick in (("MIN", min), ("MAX", max)):
            formulas.append(Formula(f"={name}([@{one}],[@{other}])", lambda row, _, pick=pick: (
                pick([row[each] for each in (one, other) if row[each] is not None],
                     default=0))))
        if all(values_of(rows, other)):
            formulas.append(Formula(f"=[@{one}]/[@{other}]", lambda row, _: (
                (row[one] or 0) / row[other])))
    if kinds == {DATES} and is_full(rows, one) and is_full(rows, other):
        formulas.append(Formula(f"=[@{one}]-[@{other}]", lambda row, _: (
            datetime.date.fromisoformat(row[one]) - datetime.date.fromisoformat(row[other])
        ).days))
    return formulas


def random_chain(seed: int) -> Chain:
    """The chain a seed gives, always the same: a pick of the Table's columns, up to five steps
    that leave a row, and two formulas."""
    draw = random.Random(seed)
    first = picked(["id", *draw.sample(list(SOURCE_ROWS[0])[1:], draw.randint(2, 5))])
    steps, rows = [first], first.work(SOURCE_ROWS)
    for number in range(draw.randint(1, 5)):
        step = step_drawn(draw, rows, f"c{number}")
        after = step.work(rows) if step else []
        if after:
            steps.append(step)
            rows = after
    formulas = []
    while len(formulas) < 2:
        one, other = draw.choice(list(rows[0])), draw.choice(list(rows[0]))
        formulas.append(draw.choice(formulas_of_two(rows, one, other)
                                    or formulas_of_a_column(rows, one)))
    return Chain(steps, formulas, rows)
