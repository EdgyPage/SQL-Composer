"""Every Hive the converter gives in a test, read back (Toolbox 9, ticket 61).

A column or Table named by a word Hive reserves, `select` or `group`, once went into the Hive as
it was, so Hive couldn't read the query, and no test said so. `install` keeps each final's Hive
of each `WorkbookHive` a test makes, whatever way the test asked for it, and conftest.py's
`every_workbook_hive_reads_back` then fails a test whose Hive `why_not_read_back` finds fault
with. A `<name>` the person fills in stands for a plain name.
"""

from __future__ import annotations

import functools
import inspect
import re

from sqlglot_composer.sql_builder.core import writing
from sqlglot_composer.sql_builder.core.trees import plain_name
from sqlglot_composer.sql_builder.workbooks.hive import WorkbookHive

TO_FILL_IN = re.compile(r"<(\w+)>")

# Each final's Hive this test made so far.
hive_made_by_this_test: list[str] = []


def install() -> None:
    """Keep the Hive of each WorkbookHive made, once per run."""
    original_init = WorkbookHive.__init__

    @functools.wraps(original_init)
    def recorded_init(self: WorkbookHive, *args: object, **kwargs: object) -> None:
        original_init(self, *args, **kwargs)
        # Not the snapshot's recorded sql_text: a user is shown none of these texts.
        written = inspect.unwrap(writing.sql_text)
        hive_made_by_this_test.extend(written(tree) for tree in self.finals.values())

    WorkbookHive.__init__ = recorded_init


@functools.lru_cache(maxsize=None)
def why_not_read_back(hive: str) -> str:
    """Why Hive couldn't read a query back: sqlglot can't, or a name in it that isn't plain, as
    the Toolbox's `plain_name` says, isn't in backticks. "" where it can."""
    try:
        (tree,) = writing.read_hive(TO_FILL_IN.sub(r"to_fill_in_\1", hive))
    except Exception as error:  # noqa: BLE001 - whatever sqlglot raises, the Hive is at fault
        return f"sqlglot can't read it: {error}"
    bare = sorted({node.this for node in tree.walk()
                   if node.key == "identifier" and not node.args.get("quoted")
                   and not plain_name(node.this)})
    return f"not in backticks: {', '.join(bare)}" if bare else ""


def take_faults() -> list[str]:
    """Take the Hive this test made, and give back each fault found, with its Hive."""
    faults = [f"{why}\n{hive}" for hive in dict.fromkeys(hive_made_by_this_test)
              if (why := why_not_read_back(hive))]
    hive_made_by_this_test.clear()
    return faults
