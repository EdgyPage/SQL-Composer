"""Each step SQL Builder offers, and how each is written into the Formula workbook it saves
(Toolbox 9, planning 02, 09 and 10; toolbox-9-build tickets 54 to 56 and 64; ADR 0019).

A step is a row of STEPS: the template it fills to write itself into the workbook, an M step of
a Power Query (M is Power Query's formula language) or a formula column's formula, and what it
asks for each slot of it. What a step offers is read from the conversion's own tables when it is
drawn, so it can't offer what the conversion can't convert: the totals,
`power_query.LIST_AGGREGATES`; the join kinds, `power_query.JOIN_KINDS`; and the comparisons,
`formulas.COMPARISONS`. A new step lands in the conversion first, then here, as a row of STEPS,
and in `builder_answers.py`, which opens it again.

`shape_written` gives a shape's M step and `formula_written` a formula column's formula. Neither
knows what shapes stand around it: `drawing.py` does.
"""

from __future__ import annotations

import itertools
import re
from typing import NamedTuple

from .workbooks import builder_answers, power_query
from .workbooks.m_reader import KEYWORDS
from .pasted import Rows, cell_value, is_same_type, unused_name, value_text

# What a step writes into the workbook.
QUERY = "query"  # an M step of a Power Query, which loads its result into a Table
FORMULA_COLUMN = "formula column"  # a column of a Table, worked out by a formula on each row

# How SQL Builder asks for each slot of a step's template, and how it writes the answer into the
# template. The rows before, and the other table, it fills in itself.
ROWS_BEFORE = "rows before"  # the M step before this one
OTHER_TABLE = "other table"  # one of the pasted tables, chosen; its M step
COLUMNS = "columns"  # some of the columns before this step, chosen: an M list, {"a", "b"}
OTHER_COLUMNS = "other columns"  # some of the other table's columns: an M list
KEY_PAIRS = "key pairs"  # the columns that match, one of each side: this side's, an M list
OTHER_KEYS = "other keys"  # the other side of KEY_PAIRS, which asks for both: an M list
RENAMES = "renames"  # a new name for any chosen column: an M list of pairs, {{"a", "b"}}
CONDITIONS = "conditions"  # a Filter's conditions, all or any of them, each as CONDITION
NAME = "name"  # a new column's name: letters, digits and _
TOTALS = "totals"  # a Group's totals, at least one, each as TOTAL
JOIN_KIND = "join kind"  # one of M's join kinds the conversion reads
FORMULA = "formula"  # a formula, as typed in Excel after its =
ORDER = "order"  # the columns a group's rows are ordered by, each with its direction
COUNT = "count"  # a whole number, 1 or more
NUMBER = "number"  # a row number's column: its name, and whether it is kept in the rows
COMPARISON = "comparison"  # what a Compare with its group works out, one of COMPARES
NUMBER_COLUMN = "number column"  # one column before this step, chosen, to add up
FILLED_IN = "filled in"  # written from the other answers


class Step(NamedTuple):
    """One step offered: its kind; what it is called; what it writes into the workbook, QUERY
    or FORMULA_COLUMN; the template filled to write it, each `{slot}` replaced by its answer;
    and, for each slot in order, how it is asked for (ROWS_BEFORE, COLUMNS and the rest) and
    what is asked."""

    kind: str
    label: str
    writes: str
    template: str
    slots: dict[str, tuple[str, str]]


# A Pick can come from a query with no renaming step around it.
SELECT_COLUMNS = "Table.SelectColumns({source}, {columns})"

# Each group's rows numbered in order: a step of its own in a Compare's row number, and inside a
# Keep. {expanded} is every other column and the number.
NUMBERED_ROWS = (
    "Table.ExpandTableColumn(Table.Group({source}, {keys}, {{{rows}, each "
    "Table.AddIndexColumn(Table.Sort(_, {order}), {number}, 1, 1)}}), {rows}, {expanded})")
# What is filled in where rows are numbered: a name for each group's rows, and the columns to
# expand and to give, in order.
NUMBERING = {"rows": (FILLED_IN, ""), "expanded": (FILLED_IN, ""), "columns": (FILLED_IN, "")}

# Each step offered, in the order its buttons show them. Each template is the M or
# the formula the conversion reads, as file 12 (a Power Query) and file 11 (a formula) teach.
STEPS = (
    Step("pick", "Pick and rename", QUERY,
         "Table.RenameColumns(" + SELECT_COLUMNS + ", {renames})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "columns": (COLUMNS, "The columns to keep"),
          "renames": (RENAMES, "A new name for any of them, or leave it blank")}),
    Step("new_column", "New column", FORMULA_COLUMN, "={formula}",
         {"name": (NAME, "The new column's name"),
          "formula": (FORMULA, "Its formula, as you type it in Excel after the =, a column "
                               "of the same row written [@column]")}),
    Step("filter", "Filter", QUERY,
         "Table.SelectRows({source}, each {conditions})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "conditions": (CONDITIONS, "Keep the rows where")}),
    Step("group", "Group and total", QUERY,
         "Table.Group({source}, {keys}, {{totals}})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "keys": (COLUMNS, "Tick what makes a group, such as job_id for one row per job, "
                            "or tick none for one row of the whole table"),
          "totals": (TOTALS, "The totals")}),
    Step("join", "Join", QUERY,
         "Table.ExpandTableColumn(Table.NestedJoin({source}, {keys}, {other}, {other_keys}, "
         '"joined", JoinKind.{kind}), "joined", {columns})',
         {"source": (ROWS_BEFORE, "The rows before"),
          "other": (OTHER_TABLE, "The other table, whose columns you want beside these rows"),
          "keys": (KEY_PAIRS, "The columns to match on, a pair on each line: a column of the "
                              "rows before, and the other table's column it equals. The SQL "
                              "matches them in this order"),
          "other_keys": (OTHER_KEYS, ""),
          "kind": (JOIN_KIND, "Which rows to keep"),
          "columns": (OTHER_COLUMNS, "The other table's columns to bring")}),
    Step("stack", "Stack", QUERY, "Table.Combine({{source}, {other}})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "other": (OTHER_TABLE, "Stack the rows of the table")}),
    Step("keep", "Keep the first rows of each group", QUERY,
         "Table.SelectColumns(Table.SelectRows(" + NUMBERED_ROWS
         + ", each [{number_column}] {kept}), {columns})",
         {"source": (ROWS_BEFORE, "The rows before"),
          "keys": (COLUMNS, "Tick what makes a group, such as job_id for one group per "
                            "job, or tick none to make the whole table one group"),
          "order": (ORDER, "Put each group's rows in order of"),
          "count": (COUNT, "How many rows of each group to keep, from the first"),
          "number": (NUMBER, "Optional: a column with each row's number in its group, 1 for "
                             "the first"),
          "number_column": (FILLED_IN, ""), "kept": (FILLED_IN, ""), **NUMBERING}),
    Step("compare", "Compare with its group", FORMULA_COLUMN, "={formula}",
         {"source": (ROWS_BEFORE, "The rows before"),
          "name": (NAME, "The new column's name"),
          "comparison": (COMPARISON, "What it holds"),
          "keys": (COLUMNS, "Tick what makes a group, such as job_id for one group per "
                            "job, or tick none to make the whole table one group"),
          "column": (NUMBER_COLUMN, "Add up the column"),
          "order": (ORDER, "Put each group's rows in order of"),
          "formula": (FILLED_IN, "")}),
)

# One condition of a Filter, and one total of a Group, as they are written. {column} is a
# column's name and {compared} a value or another column; {total} is the total's own M.
CONDITION = "[{column}] {comparison} {compared}"
TOTAL = '{"{name}", each {total}, type number}'
# The two totals that count, each with its M and what it gives. A blank is no value to Hive's
# COUNT(DISTINCT), which the conversion writes.
COUNTS = {
    builder_answers.COUNT_ROWS: ("Table.RowCount(_)", "how many rows"),
    builder_answers.COUNT_DIFFERENT: ("List.Count(List.Distinct([{column}]))",
                                      "blanks left out"),
}


class Compare(NamedTuple):
    """One thing a Compare with its group works out: its name; what it gives, in the words
    shown beside it; what it writes, FORMULA_COLUMN or QUERY; its template; which of the
    step's slots it asks beside the name; whether it may be ordered by several columns; the
    name its column starts with; and a note on what tied rows give."""

    kind: str
    words: str
    writes: str
    template: str
    asks: tuple[str, ...]
    has_several_orders: bool
    column: str
    note: str = ""


# What a Compare with its group works out. In a formula, {added_up} is the column added up and
# {ordered_by} the one that orders the rows, each whole; {this_row} is the latter on this row
# alone; {of_the_group} matches each column of the group on this row's;
# {so_far} and {ahead} are the signs of the rows up to this one, and before it.
COMPARES = (
    Compare(builder_answers.RUNNING_TOTAL, "the values added up from the first row to this one",
            FORMULA_COLUMN,
            'SUMIFS({added_up}{of_the_group}, {ordered_by}, "{so_far}"&{this_row})',
            ("keys", "column", "order"), False, "running_total",
            "Rows of a group that tie are added together: each shows the total with all of "
            "them."),
    Compare(builder_answers.RANK, "1 for the first row, and the same rank for rows that tie",
            FORMULA_COLUMN, 'COUNTIFS({ordered_by}, "{ahead}"&{this_row}{of_the_group})+1',
            ("keys", "order"), False, "rank_in_group",
            "Rows of a group that tie get the same rank, and the ranks they fill are left out: "
            "1, 1, 3."),
    Compare(builder_answers.ROW_NUMBER, "1 for the first row, 2 for the next, no number twice",
            QUERY, "Table.SelectColumns(" + NUMBERED_ROWS + ", {columns})",
            ("keys", "order"), True, "number_in_group"),
    Compare(builder_answers.GROUP_TOTAL, "the values of the whole group added up",
            FORMULA_COLUMN, "SUMIFS({added_up}{of_the_group})", ("keys", "column"), False,
            "group_total"),
)
# A group's total where the group is the whole table: SUMIFS needs a column to match.
TOTAL_OF_ALL = "SUM({added_up})"

# The two ways to order a group's rows, in the words shown.
ORDER_WORDS = {
    "descending": "newest or largest first",
    "ascending": "oldest or smallest first",
}

# What each of M's aggregates gives, in the words shown beside it.
AGGREGATE_WORDS = {
    "List.Sum": "the values added up",
    "List.Max": "the largest value",
    "List.Min": "the smallest value",
    "List.Average": "the average",
    "List.StandardDeviation": "how far the values spread, their standard deviation",
}

# What each of M's join kinds keeps, in the words shown beside it.
JOIN_KIND_WORDS = {
    "LeftOuter": "every row before, and the other's where they match",
    "Inner": "only the rows that match",
    "RightOuter": "every row of the other, and these where they match",
    "FullOuter": "every row of both",
    "LeftAnti": "the rows before that match none of the other's",
    "RightAnti": "the other's rows that match none of these",
}

# The rows SQL Builder starts with, to show what it does before you paste your own.
SAMPLES = (
    ("job_runs", "run_id,job_id,status,duration_mins,dt\n"
                 "1,10,SUCCESS,12,2026-09-24\n2,10,FAILED,3,2026-09-24\n"
                 "3,11,SUCCESS,40,2026-09-24\n4,12,RETRY,7,2026-09-25\n"
                 "5,11,SUCCESS,35,2026-09-25"),
    ("jobs", "job_id,job_name,team\n10,nightly_load,data\n11,billing_rollup,finance\n"
             "12,email_digest,growth"),
)


# A piece of someone's SQL that no shape says, kept as they wrote it (toolbox-9-build ticket
# 59). hive_reader.py draws one, and no button adds one, so it isn't among STEPS.
AS_WRITTEN = Step("as_written", "As written", QUERY, "", {
    "source": (ROWS_BEFORE, "The rows before"), "columns": (FILLED_IN, "")})
# Its template, by what it is.
AS_WRITTEN_TEMPLATES = {
    builder_answers.WRITTEN_COLUMN: "Table.AddColumn({source}, {name}, each "
                                    "SQLBuilder.AsWritten({written}, {why}, {others}))",
    builder_answers.WRITTEN_FILTER: "Table.SelectRows({source}, each "
                                    "SQLBuilder.AsWritten({written}, {why}, {others}))",
    builder_answers.WRITTEN_QUERY: "SQLBuilder.AsWritten({source}, {written}, {why}, "
                                   "{columns}, {others})",
}
STEP_OF = {step.kind: step for step in (*STEPS, AS_WRITTEN)}
COMPARE_OF = {compare.kind: compare for compare in COMPARES}


class Total(NamedTuple):
    """One total a Group offers: its kind, its M, and what it gives, in words."""

    kind: str
    m: str
    words: str

    @property
    def reads_a_column(self) -> bool:
        """Whether it is a total of a column, as all are but a count of rows."""
        return "{column}" in self.m


def totals_offered() -> dict[str, Total]:
    """Each total a Group offers, by its kind: the conversion's own aggregates of a column, read
    now, and the two that count."""
    offered = {name: Total(name, name + "([{column}])", AGGREGATE_WORDS.get(name, ""))
               for name in power_query.LIST_AGGREGATES}
    return offered | {kind: Total(kind, m, words) for kind, (m, words) in COUNTS.items()}


# --- What a shape asks, and writes ------------------------------------------------------------


def is_query_step(kind: str, answers: dict[str, object]) -> bool:
    """Whether a shape is a step of a Power Query, not a formula column. Of what a Compare works
    out, the row number alone is one."""
    writes = COMPARE_OF[answers["comparison"]].writes if kind == "compare" else (
        STEP_OF[kind].writes)
    return writes == QUERY


def is_slot_asked(kind: str, answers: dict[str, object], slot: str) -> bool:
    """Whether a shape's step asks for `slot` as it stands: a Compare's questions follow what it
    works out, and a Join's columns wait for its table."""
    if kind == "join" and slot in ("keys", "columns"):
        return answers["other"] != ""
    return (kind != "compare" or slot not in ("keys", "column", "order")
            or slot in COMPARE_OF[answers["comparison"]].asks)


def has_several_orders(kind: str, answers: dict[str, object]) -> bool:
    """Whether a shape may order its rows by several columns, the later ones for rows that
    tie."""
    return kind == "keep" or COMPARE_OF[answers["comparison"]].has_several_orders


def orders_of(kind: str, answers: dict[str, object]) -> list[dict[str, str]]:
    """What orders a shape's rows: the first column alone where it takes one."""
    return answers["order"] if has_several_orders(kind, answers) else answers["order"][:1]


def key_pairs(answers: dict[str, object]) -> list[tuple[str, str]]:
    """The columns a Join matches, in order: one of the rows before with the other table's, ""
    for a side still to choose. A Join with none yet has one pair, both its sides to choose."""
    pairs = itertools.zip_longest(answers["keys"], answers["other_keys"], fillvalue="")
    return list(pairs) or [("", "")]


def renames_of_kept(answers: dict[str, object]) -> dict[str, str]:
    """A Pick's new names, of the columns it keeps alone, by each column's name."""
    return {column: name for column, name in answers["renames"].items()
            if column in answers["columns"]}


def conditions_of(conditions: dict[str, object]) -> list[tuple[str, dict[str, str]]]:
    """Every condition of a Filter, those in its groups too, each with its place: "2", or "2.1"
    for the first of the group that is its second."""
    placed = []
    for number, item in enumerate(conditions["items"], start=1):
        if "items" in item:
            placed += [(f"{number}.{inside}", condition)
                       for inside, condition in enumerate(item["items"], start=1)]
        else:
            placed.append((str(number), item))
    return placed


def is_blank_test(condition: dict[str, str]) -> bool:
    """Whether a condition tests its column alone, for a blank."""
    return condition["comparison"] in builder_answers.BLANK_TESTS


def other_match(match: str) -> str:
    """How a group inside a Filter joins its conditions: any of them where the Filter keeps the
    rows all of its own are true for, and the other way round."""
    [other] = [each for each in builder_answers.MATCHES if each != match]
    return other


def m_text(name: object) -> str:
    """A name or a text as M writes it, in its quotes."""
    return '"' + str(name).replace('"', '""') + '"'


def m_name(name: str) -> str:
    """The name of a step or a query as M writes it: in #"..." where M wouldn't read it as a
    name alone, such as error or 2026_runs."""
    if name in KEYWORDS or re.fullmatch(r"[A-Za-z_]\w*", name) is None:
        return "#" + m_text(name)
    return name


def m_list(names: list[str]) -> str:
    """Names as an M list."""
    return "{" + ", ".join(m_text(name) for name in names) + "}"


def _m_column(column: str) -> str:
    """A column's name as M writes it in brackets."""
    return column if re.fullmatch(r"[A-Za-z_]\w*", column) else "#" + m_text(column)


def _filled(template: str, values: dict[str, str]) -> str:
    """`template` with each {slot} that `values` has written as its value."""
    def value_of(found: re.Match[str]) -> str:
        return values.get(found[1], found[0])
    return re.sub(r"\{(\w+)\}", value_of, template)


def shape_written(kind: str, answers: dict[str, object], step_before: str, before: Rows) -> str:
    """A shape's step, written: its template with each slot's answer in its place, `step_before`
    the M step before it and `before` its columns."""
    if kind == "as_written":
        return _as_written(answers, step_before)
    step = STEP_OF[kind]
    template = step.template
    if kind == "compare":
        template = COMPARE_OF[answers["comparison"]].template
    if kind == "pick" and not renames_of_kept(answers):
        template = SELECT_COLUMNS
    values = {slot: _slot_written(asked, kind, answers, slot, before)
              for slot, (asked, _) in step.slots.items()
              if asked not in (ROWS_BEFORE, FILLED_IN)}
    if kind in ("keep", "compare"):
        values |= _numbering_written(kind, answers, before.columns)
    return _filled(template, {**values, "source": m_name(step_before)})


def _as_written(answers: dict[str, object], step_before: str) -> str:
    """The step that holds Hive as written, and each table the Hive names, by its M step."""
    pairs = [f"{{{m_text(name)}, {other}}}" for name, other in answers["others"].items()]
    return _filled(AS_WRITTEN_TEMPLATES[answers["part"]], {
        "source": step_before, "name": m_text(answers["name"]),
        "written": m_text(answers["written"]), "why": m_text(answers["why"]),
        "columns": m_list(answers["columns"]),
        "others": "{" + ", ".join(pairs) + "}"})


def others_of(answers: dict[str, object]) -> list[str]:
    """The tables a shape brings in beside the rows before: a Join's or a Stack's one, "" while
    none is chosen, and each that Hive as written names."""
    if "other" in answers:
        return [str(answers["other"])]
    return list(answers.get("others", {}).values())


def rename_other(answers: dict[str, object], name: str, renamed: str) -> None:
    """Rename a table in the answers of a shape that brings it in."""
    if answers.get("other") == name:
        answers["other"] = renamed
    for named, other in answers.get("others", {}).items():
        if other == name:
            answers["others"][named] = renamed


def _slot_written(asked: str, kind: str, answers: dict[str, object], slot: str, before: Rows
                  ) -> str:
    """The text a slot's answer is written as in its step's template, by how it is asked."""
    answer = answers[slot]
    if asked in (COLUMNS, OTHER_COLUMNS, KEY_PAIRS, OTHER_KEYS):
        return m_list(answer)
    if asked == RENAMES:
        pairs = [m_list([old, new]) for old, new in renames_of_kept(answers).items()]
        return "{" + ", ".join(pairs) + "}"
    if asked == CONDITIONS:
        return _conditions_written(answer, before)
    if asked == TOTALS:
        return ", ".join(_total_written(total) for total in answer)
    if asked == ORDER:
        orders = [f"{{{m_text(each['column'])}, {builder_answers.ORDERS[each['direction']]}}}"
                  for each in orders_of(kind, answers)]
        return "{" + ", ".join(orders) + "}"
    return m_name(str(answer)) if asked == OTHER_TABLE else str(answer)


def _conditions_written(conditions: dict[str, object], before: Rows) -> str:
    """A Filter's conditions in M, a group of them in brackets."""
    inside = f" {builder_answers.MATCHES[other_match(conditions['match'])]} "
    written = []
    for item in conditions["items"]:
        if "items" in item:
            group = inside.join(_condition_written(each, before) for each in item["items"])
            written.append(f"({group})")
        else:
            written.append(_condition_written(item, before))
    return f" {builder_answers.MATCHES[conditions['match']]} ".join(written)


def _condition_written(condition: dict[str, str], before: Rows) -> str:
    column = _m_column(condition["column"])
    if is_blank_test(condition):
        return f"[{column}] {builder_answers.BLANK_TESTS[condition['comparison']]} null"
    compared = f"[{_m_column(condition['other'])}]"
    if condition["with"] == "value":
        value = compared_value(condition, before)
        compared = m_text(value) if isinstance(value, str) else value_text(value)
    return _filled(CONDITION, {"column": column, "comparison": condition["comparison"],
                               "compared": compared})


def _total_written(total: dict[str, str]) -> str:
    m = _filled(totals_offered()[total["kind"]].m, {"column": _m_column(total["column"])})
    return _filled(TOTAL, {"name": total["name"].replace('"', '""'), "total": m})


def _numbering_written(kind: str, answers: dict[str, object], columns: list[str]
                       ) -> dict[str, str]:
    """What a step that numbers the rows of a group names and lists: the number, and the
    `columns` before it, the group's own left out where its rows are expanded. A Keep's number
    takes a name no column has where it is taken out of the rows again."""
    name, keeps = answers.get("name", ""), True
    if kind == "keep":
        name, keeps = answers["number"]["name"], answers["number"]["keeps"]
    number = name if keeps else unused_name(name or "n", columns)
    others = [column for column in columns if column not in answers["keys"]]
    count = int(answers.get("count", 1))
    return {"number": m_text(number), "number_column": _m_column(number),
            "kept": "= 1" if count == 1 else f"<= {count}",
            "rows": m_text(unused_name("rows", columns)), "expanded": m_list([*others, number]),
            "columns": m_list([*columns, number] if keeps else columns)}


# --- The value a condition compares with ------------------------------------------------------


def compared_value(condition: dict[str, str], before: Rows) -> str | int | float | bool:
    """The value a condition compares its column with: text where you put it in double quotes,
    else as the column's pasted values are, a number, true or false, or text. A column a step
    made has none to go by, so its value is read as you typed it, but for text a query you
    opened holds."""
    typed = condition["value"].strip()
    value = cell_value(typed)
    is_opened_text = condition.get("opened_text") == condition["value"] and typed != '""'
    if not is_opened_text and _is_quoted(typed, '"'):
        return typed[1:-1].replace('""', '"')
    pasted = [each for each in before.values.get(condition["column"], []) if each is not None]
    if pasted:
        return value if all(is_same_type(each, value) for each in pasted) else typed
    return typed if is_opened_text else value


def conditions_in_words(conditions: dict[str, object]) -> str:
    """A Filter's conditions, such as "mins > 10 and (team is blank or mins > limit)"."""
    joined = {"all": " and ", "any": " or "}
    words = []
    for item in conditions["items"]:
        if "items" in item:
            inside = joined[other_match(conditions["match"])].join(
                _condition_in_words(each) for each in item["items"])
            words.append(f"({inside})")
        else:
            words.append(_condition_in_words(item))
    return joined[conditions["match"]].join(words)


def _condition_in_words(condition: dict[str, str]) -> str:
    tested = f"{condition['column']} {condition['comparison']}"
    if is_blank_test(condition):
        return tested
    return f"{tested} {condition['other' if condition['with'] == 'column' else 'value']}"


def quotes_note(place: str, condition: dict[str, str]) -> str:
    """What to say of quotes typed around a condition's value, or "": SQL Builder reads a text
    as it is typed. Double quotes stay only around what would be read as a number, or as true or
    false, or around nothing, an empty text."""
    typed = condition["value"].strip()
    if not _is_typed(condition):
        return ""
    kept = quotes_kept_note(place, condition)
    if kept:
        return kept
    if (_is_quoted(typed, '"') and typed != '""'
            and isinstance(cell_value(typed[1:-1]), str)):
        return (f"In condition {place}, a text needs no quotes. You can type {typed[1:-1]} "
                "without the quotes.")
    return ""


def quotes_kept_note(place: str, condition: dict[str, str]) -> str:
    """What to say of single quotes typed around a condition's value, or "": they are part of
    the text it compares with, so most often no row meets it."""
    typed = condition["value"].strip()
    if not _is_typed(condition) or not _is_quoted(typed, "'"):
        return ""
    return (f"In condition {place}, the quotes are read as part of the text. Type "
            f"{typed[1:-1]} without the quotes.")


def _is_typed(condition: dict[str, str]) -> bool:
    """Whether a condition compares its column with a value the person typed."""
    return (not is_blank_test(condition) and condition["with"] == "value"
            and condition.get("opened_text") != condition["value"])


def _is_quoted(text: str, quote: str) -> bool:
    return len(text) > 1 and text.startswith(quote) and text.endswith(quote)


# --- A formula --------------------------------------------------------------------------------

# A column of the same row in a formula, [@x] or [@[x y]]; or text in quotes, left as it is.
SAME_ROW_COLUMN = re.compile(r'"(?:[^"]|"")*"|\[@\[([^\]]+)\]\]|\[@([^\]\[]+)\]')


def formula_written(kind: str, answers: dict[str, object], table: str) -> str:
    """The formula of a shape that is a formula column, as the workbook's file holds it on
    `table`: a New column's [@x] written t[[#This Row],[x]], or what a Compare writes."""
    if kind == "new_column":
        def stored(found: re.Match[str]) -> str:
            column = found[1] or found[2]
            return f"{table}[[#This Row],[{column}]]" if column else found[0]
        return SAME_ROW_COLUMN.sub(stored, answers["formula"])
    [order] = answers["order"][:1]
    compare = COMPARE_OF[answers["comparison"]]
    template = compare.template
    if "order" not in compare.asks and not answers["keys"]:
        template = TOTAL_OF_ALL
    return _filled(template, {
        "added_up": _whole_column(table, answers["column"]),
        "ordered_by": _whole_column(table, order["column"]),
        "this_row": _this_rows(table, order["column"]),
        "so_far": builder_answers.ROWS_SO_FAR[order["direction"]],
        "ahead": builder_answers.ROWS_AHEAD[order["direction"]],
        "of_the_group": "".join(f", {_whole_column(table, key)}, {_this_rows(table, key)}"
                                for key in answers["keys"])})


def _whole_column(table: str, column: str) -> str:
    return f"{table}[{_escaped(column)}]"


def _this_rows(table: str, column: str) -> str:
    """A column of the same row, as the workbook's file holds it."""
    return f"{table}[[#This Row],[{_escaped(column)}]]"


def _escaped(column: str) -> str:
    """A column's name in a formula: Excel puts a ' before each of these marks in it."""
    return re.sub(r"[\[\]#'@]", r"'\g<0>", column)
