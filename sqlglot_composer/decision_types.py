"""The Decision types and texts: each kind of Decision, a table's kind, how it is written, a
Pivot filter's answer, and what a file holds in place of an answer.

It isn't for you to call. The engine's own, which a Table reference is written with, are in
core/tables.py.
"""

from __future__ import annotations

import ast
import re
from enum import StrEnum

from .core.shared import split_table_name

LOCATION = "location"
KEY = "key"
GUESSED_TYPE = "guessed type"
COLUMN_NAME = "column name"
TAG = "tag"
NAME = "name"
SOURCE = "source"
PIVOT_FILTER = "Pivot filter"
TABLE_KIND = "table kind"
TABLE_WRITE = "table write"
TABLE_VERSION = "version column"
SEED_LIMIT = "seed limit"
# What check() and step 1's report write for each answer still to give, in the DECISIONS
# they print to paste: an answer left so is no answer.
FILL_IN = "<FILL IN>"
# The decisions cell's name, as a Workflow's notebook holds it.
DECISIONS_NAME = "DECISIONS"
# The kinds the decisions cell answers, each by its name there; a placeholder is filled in by
# hand.
ANSWERS = {LOCATION: "location", KEY: "key", GUESSED_TYPE: "types", COLUMN_NAME: "columns",
           TAG: "tags", NAME: "name",
           SOURCE: "sources", PIVOT_FILTER: "pivot_filters", TABLE_KIND: "kind",
           TABLE_WRITE: "write", TABLE_VERSION: "version", SEED_LIMIT: "seed"}
ANSWERED_KINDS = tuple(ANSWERS)


class PivotFilterAnswer(StrEnum):
    """Each answer a Pivot filter's Decision takes (Toolbox 8.9): keep the filter as
    converted, the selection alone; or keep every value, by folding its column into what one
    row is, by writing one batch per value, each run its value, into a Partition of its own,
    or by making a table per value. "proposed" answers KEEP."""

    KEEP = "keep"
    FOLD = "fold"
    BATCH = "batch"
    TABLES = "tables"


class TableKind(StrEnum):
    """Each kind a Saved table is (Toolbox 8.10), by what each write does to the rows already
    there: a Rebuilt table is replaced whole by each write; a History table keeps them, each
    write adding rows or replacing some, such as one day's Partition, so it needs a Seed."""

    REBUILT = "rebuilt"
    HISTORY = "history"


class TableWrite(StrEnum):
    """How each write of a History table adds its rows (Toolbox 8.10, ticket 12): it appends
    every row it gives; it replaces each Partition its rows land in; it is a New-rows write,
    adding only the rows the table doesn't hold yet, INSERT_INTO(..., only_new_rows=True); or
    it is a Newest-version write, keeping per Key and Partition only the row with the highest
    Version column, INSERT_OVERWRITE(..., newest_version=...) (Toolbox 8.11, ticket 03)."""

    APPEND = "append"
    REPLACE_PARTITION = "replace_partition"
    NEW_ROWS = "new_rows"
    NEWEST_VERSION = "newest_version"


# The decisions cell's answer that leaves out the table of a script's Final query, its last
# query, or keeps it (Toolbox 8.10, ticket 11): False leaves it out, True keeps it. Never open,
# as a table no answer leaves out is kept, it is written into the batch's record, not a line.
KEEP = "keep"
PLACEHOLDER_WORD = re.compile(r"<[A-Z][A-Z_]*>")
# What new_table's Table reference holds for a Saved table's columns, until
# project.reference_from_logic writes them from its logic.
COLUMNS = "<COLUMNS>"


def has_columns_written(text: str) -> bool:
    """Whether a Table reference's code lists its columns: not new_table's <COLUMNS>, nor an
    older Template's <COLUMN> and <COLUMN_TYPE>, left for its logic to write."""
    return COLUMNS[:-2] not in code_of(text)


def code_of(text: str) -> str:
    """A Python file's text but its module docstring, which may name a <...> or a TODO of its
    own; read by its quotes when the file doesn't parse yet, as a <...> left stops Python."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return _after_docstring(text)
    if ast.get_docstring(tree, clean=False) is None:
        return text
    return "\n".join(text.split("\n")[tree.body[0].end_lineno:])


def _after_docstring(text: str) -> str:
    """A file's text after a module docstring that opens it, read by its quotes."""
    if not text.startswith('"""'):
        return text
    closing = text.find('"""', 3)
    if closing < 0:
        return text
    return text[closing + 3:]


def location_under(root: str, table: str) -> str:
    """A table's own folder under its Database's location_root, <root>/<db>.db/<table>:
    "/data/team" gives mart_dev.weekly_ops "/data/team/mart_dev.db/weekly_ops"."""
    database, short = split_table_name(table)
    return f"{root.rstrip('/')}/{database}.db/{short}"
