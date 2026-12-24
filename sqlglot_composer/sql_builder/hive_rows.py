"""The rows a query gives, as the shapes that give them (toolbox-9-build ticket 59).

A `Rows` is what `hive_reader.py` draws one line into: its shapes so far, the columns after
them, and which of those columns the SQL shows, under which name. A column is taken out or
renamed by one Pick at the end, so shapes the SQL writes in one SELECT stay side by side.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlglot import exp

from ..core.writing import sql_text
from ..workbooks import builder_answers
from ..workbooks.power_query import ROWS_BEFORE
from .drawing import Shape, new_order
from .hive_formulas import filter_conditions, with_reserved_names_quoted
from .pasted import name_among, unused_name


@dataclass
class Line:
    """A named line of shapes, from a pasted table or a line before it, whose name `start` is.
    MERGE: ticket 68's `drawing.Line`, which has these fields, takes this one's place."""

    name: str
    start: str
    shapes: list[Shape]


@dataclass
class DrawnRows:
    """Rows as drawn so far: the table or the line they start from; the shapes; the columns
    after them; `shown`, each column the SQL gives, by its name there, in order; and whether
    their table may have columns the SQL doesn't name, which nothing yet leaves out."""

    start: str
    columns: list[str]
    shapes: list[Shape] = field(default_factory=list)
    shown: dict[str, str] = field(default_factory=dict)
    may_have_more: bool = False
    pick_before: Shape | None = None  # the Pick `add` put before a shape itself

    def add(self, kind: str, answers: dict[str, object]) -> None:
        """Draw a shape after the others. Before one that names a column, a Pick of those the
        SQL names, as its table may have another of that name, which its CSV would say; and
        before a whole query over shapes, which would then read every column the table has."""
        if answers.get("part") == builder_answers.WRITTEN_QUERY:
            needs_them_alone = self.shapes != []
        else:
            needs_them_alone = kind not in ("pick", "group") and (
                builder_answers.columns_after(kind, answers, self.columns) != self.columns)
        if self.may_have_more and self.columns and needs_them_alone:
            self.add("pick", {"columns": list(self.columns), "renames": {}})
            self.pick_before = self.shapes[-1]
        self.shapes.append(Shape(kind, answers))
        self.columns = builder_answers.columns_after(kind, answers, self.columns)
        if kind in ("pick", "group"):
            self.may_have_more = False

    def new_name(self, name: str) -> str:
        """`name`, or, where a column has it, with a number."""
        return unused_name(name, self.columns)

    # --- Filters ------------------------------------------------------------------------------

    def keep_where(self, parts: list[exp.Expression]) -> bool:
        """Draw conditions that all hold as a Filter, one of them as a Keep where it takes the
        first rows a row number just drawn counts; False where no one Filter says them."""
        for part in parts:
            if self._keep_first(part):
                rest = [each for each in parts if each is not part]
                return not rest or self.keep_where(rest)
        rest = parts
        conditions = filter_conditions(exp.and_(*rest, copy=True) if len(rest) > 1 else rest[0])
        if conditions is None:
            return False
        self.add("filter", {"conditions": conditions})
        return True

    def _keep_first(self, condition: exp.Expression) -> bool:
        """Make the row number drawn last a Keep of the first rows, where the condition is
        `n = 1`, `n <= 3` or `n < 4`."""
        condition = condition.unnest()
        last = self.shapes[-1] if self.shapes else None
        if (last is None or last.kind != "compare"
                or last.answers["comparison"] != builder_answers.ROW_NUMBER
                or not isinstance(condition, (exp.EQ, exp.LTE, exp.LT))
                or not isinstance(condition.this, exp.Column)
                or condition.this.name != last.answers["name"]
                or not isinstance(condition.expression, exp.Literal)
                or not condition.expression.name.isdigit()):
            return False
        count = int(condition.expression.name) - isinstance(condition, exp.LT)
        if count < 1 or (isinstance(condition, exp.EQ) and count != 1):
            return False
        self.shapes[-1] = Shape("keep", {
            "keys": last.answers["keys"], "order": last.answers["order"], "count": str(count),
            "number": {"name": last.answers["name"], "keeps": True}})
        return True

    # --- Totals and groups --------------------------------------------------------------------

    def keep_different(self) -> None:
        """Keep one row of each that are alike in every column shown, as DISTINCT does."""
        keys = list(dict.fromkeys(self.shown.values()))
        self.add("group", {"keys": keys, "totals": [
            {"name": self.new_name("rows_alike"), "kind": builder_answers.COUNT_ROWS,
             "column": ""}]})

    # --- Hive as written ----------------------------------------------------------------------

    def write_column(self, name: str, value: exp.Expression, others: dict[str, str], why: str
                     ) -> None:
        self._write(builder_answers.WRITTEN_COLUMN, value, others, why, name=name)

    def write_filter(self, condition: exp.Expression, others: dict[str, str], why: str) -> None:
        self._write(builder_answers.WRITTEN_FILTER, condition, others, why)

    def write_query(self, query_tree: exp.Query, columns: list[str], others: dict[str, str],
                    why: str) -> None:
        self._write(builder_answers.WRITTEN_QUERY, query_tree, others, why, columns=columns)
        self.may_have_more = False

    def _write(self, part: str, tree: exp.Expression, others: dict[str, str], why: str,
               name: str = "", columns: list[str] | None = None) -> None:
        hive = sql_text(with_reserved_names_quoted(tree))
        self.add("as_written", {"part": part, "name": name, "written": hive, "why": why,
                                "columns": columns or [], "others": others})

    # --- The end of a line --------------------------------------------------------------------

    def finish(self, is_whole_line: bool = True) -> None:
        """Leave the columns shown alone, each by the name the SQL gives it, with a Pick where
        they aren't so already. A whole line has a shape at least."""
        wanted = list(self.shown.values())
        last = self.shapes[-1] if self.shapes else None
        if last is not None and last.kind == "keep" and last.answers["number"]["keeps"] and (
                last.answers["number"]["name"] not in wanted):
            last.answers["number"]["keeps"] = False
            self.columns = [each for each in self.columns
                            if each != last.answers["number"]["name"]]
            if len(self.shapes) == 2 and self.shapes[0] is self.pick_before:
                # It names no column after all.
                self.shapes, self.may_have_more = [last], True
        renames = {column: name for name, column in self.shown.items() if column != name}
        if renames or wanted != self.columns or self.may_have_more or (
                last is None and is_whole_line):
            self.add("pick", {"columns": wanted, "renames": renames})
        self.shown = {name: name for name in self.columns}

    def rename_away(self, names: list[str], owner: str) -> dict[str, str]:
        """Rename each column a table about to be joined has too, and give the new names."""
        renames = {}
        for name in names:
            column = name_among(self.columns, name)
            if column is not None:
                renames[column] = self.new_name(f"{owner}_{column}")
        if renames:
            self.add("pick", {"columns": list(self.columns), "renames": renames})
        return renames


def compare_answers(comparison: str, keys: list[str], column: str,
                    order: list[dict[str, str]]) -> dict[str, object]:
    """A Compare with its group's answers, all but its name."""
    return {"comparison": comparison, "keys": keys, "column": column,
            "order": order or [new_order() | {"direction": "ascending"}]}


def every_row() -> exp.Select:
    """`SELECT * FROM rows_before`, for the clauses a query as written adds."""
    return exp.select("*").from_(exp.to_table(ROWS_BEFORE))

