"""<DB>.<TABLE> - TODO: say in one line what one row is.

Why: TODO: who reads this table, and why it is saved rather than worked out each time.

Fill in every <...> below, brackets and all: Python stops at the first one left in its code. The
lines in UPPER_CASE at the top level, KIND and WRITE, are its Decision lines, which a Project
action rewrites; every other line is yours.
"""

from sqlglot_composer import (
    FROM, INSERT_OVERWRITE, SELECT, SavedTable, Statement, create_table, statement,
)
# each table it reads, such as: from tables.ops.job_events import job_events
from tables.<SOURCE_DB>.<SOURCE_TABLE> import <SOURCE_TABLE>

<TABLE> = SavedTable(
    "<DB>.<TABLE>",
    columns={"<COLUMN>": "<TYPE>"},  # each column write() saves, in its SELECT's order
    stored_as="<STORED_AS>",  # "ORC" or "PARQUET": choose before create()
    location="<LOCATION>",  # its own folder, such as "/data/your_team/dev/<TABLE>"
)

# "rebuilt": each write replaces the whole table; "history": each adds to the rows before.
KIND = "<rebuilt or history>"
# How a History table's write keeps the rows before: None for a Rebuilt table.
WRITE = None


def create() -> Statement:
    """Create <DB>.<TABLE>, if it isn't there yet."""
    return create_table(<TABLE>, may_exist=True)


def preview() -> Statement:
    """The rows write() would save, as a SELECT to run and check first."""
    return statement(SELECT(<SOURCE_TABLE>.<COLUMN>), FROM(<SOURCE_TABLE>))


def write() -> Statement:
    """Save the rows preview() gives, replacing the table's."""
    return statement(INSERT_OVERWRITE(<TABLE>), SELECT(<SOURCE_TABLE>.<COLUMN>),
                     FROM(<SOURCE_TABLE>))
