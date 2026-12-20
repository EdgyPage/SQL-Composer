"""Decisions: what only you decide about one table, which its Table reference shows made or not.

A Decision is one line of a table's Table reference that the Toolbox can't fill in itself,
open while it holds a `TODO:` or a `<...>`, or, for `location=`, while it is None:

- location: its `location=` line, the folder its files go in;
- Key: its `key=` line, the columns whose values name one row, or None when none do;
- guessed type: a column's line in `columns={...}` written "string" because nothing told the
  Toolbox its type;
- column name: a line of its `COLUMN_NAMES = {...}`, a column its Hive gives no name, which
  Hive names _c0, _c1 and so on by its place, by its key, "_c1", or "run_counts._c1" for one a
  CTE or a sub-query gives, and the name proposed for it (Toolbox 8.12, ticket 02); once each
  is answered, project.write_decisions writes the names into everything convert wrote and
  takes COLUMN_NAMES out;
- tag: a Script tag's line in `TAGS = {...}`, open while it holds the tag itself, which a
  Conversion writes for each <PARM="NAME"/> in the table's Hive;
- name: its `NAME = ...` line, the name proposed for a table a workbook's final became, as a
  pivot keeping Excel's default name (Toolbox 8.9), which an answer renames;
- source: a line of its `SOURCES = {...}`, the database table each source of the workbook it
  reads samples, a Table of typed rows or a plain range, proposed from its name (Toolbox 8.9),
  `ops.table1` for Table1, whatever the warehouse names it;
- Pivot filter: a line of its `PIVOT_FILTERS = {...}`, what the PivotTable it was made from
  leaves out, by the filter's field, kept as converted until answered (Toolbox 8.9), its other
  answers keeping every slice: "fold", "batch" or "tables";
- kind: its `KIND = ...` line, whether it is a Rebuilt table, which each write replaces whole,
  or a History table, which each write adds to and so needs a Seed (Toolbox 8.10), proposed
  from its write where the write says, open until an answer accepts or changes it;
- write: its `WRITE = ...` line, how each write of a History table adds its rows (Toolbox
  8.10, ticket 12): "append", every row it gives; "replace_partition", replacing each Partition
  its rows land in; "new_rows", a New-rows write, only the rows the table doesn't hold yet; or
  "newest_version", a Newest-version write (Toolbox 8.11, ticket 03), per Key and Partition
  only the row with the highest Version column; proposed from its write, open until an answer
  accepts or changes it; a Rebuilt table has none;
- version: its `VERSION = ...` line, the Version column of a Newest-version write, whose
  highest value marks a row's newest version (Toolbox 8.11, ticket 03): proposed where convert
  proposes the write, or written by the answer of the write beside it; only a table whose
  write is "newest_version" has one;
- seed limit: its `SEED = {...}` line, which of a History table's past rows its Seed loads
  (Toolbox 8.10): `{"months": 1}` proposed where a partition column holds dates alone, made
  and marked `# proposed`, else open; a Rebuilt table has none;
- partition: a Final query's table's `partitioned_by=` line (Toolbox 8.10, ticket 15), which
  the user picks, or which a partitioned Original proposes, made and marked `# proposed`;
  never open, as a table with none stays unpartitioned;
- placeholder: any other `<...>` left in its code, as a Template leaves them, filled in by
  hand.

A `key=` line project.convert proposed from a table's query, or project.reference_from_logic
from its logic, marked `# proposed`, is made, but an answer may still change it; so may an
answer change a tag's value again. Any other
`TODO:` line, such as the docstring's first line or `does_not_add_up=`, is no Decision: it
waits on nothing. You answer each in the decisions cell of a Workflow's notebook,
`DECISIONS = {"mart_dev.x": {"location": "/data/...", "key": ["a"], "types": {"b": "int"},
"tags": {"PERIOD_END": "'2026-10-31'"}}}`,
and `answered_text` gives the Table reference with each answer written into the line it
answers. It never writes over any other line that is made already, as yours is once you
change it: the answer is kept unwritten, to name.

`DECISIONS["all_tables"]` (Toolbox 8.4) answers for every table the Workflow's notebook names:
"seed", the limits of the seed's copy, "tags", each for the tables that hold it, and "kind"
(8.10), for each table with a KIND line, and "write", for each with a WRITE line.
`table_answer` gives one table's answer: all_tables' first, then the table's own over it, kind
by kind and, for tags, tag by tag. A Key, a type and a location are each table's own: the
folder every table's own goes under is a Database setting since 8.5, "location_root" in
admin/databases.py, which places a table with no location of its own as it is written.
"""

from __future__ import annotations

import ast
import datetime
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import StrEnum

from .core.shared import escaped_literal, in_words, split_table_name
from .core.writing import tag_value_problem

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
PLACEHOLDER = "placeholder"
# Every kind that waits for you, in the order check() names them.
KINDS = (LOCATION, KEY, GUESSED_TYPE, COLUMN_NAME, TAG, NAME, SOURCE, PIVOT_FILTER, TABLE_KIND,
         TABLE_WRITE, TABLE_VERSION, SEED_LIMIT,
         PLACEHOLDER)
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
# Each column a table's Hive gives no name, a line each in COLUMN_NAMES, by its key, with the
# name proposed for it, open while it holds TODO: (Toolbox 8.12, ticket 02), such as
#     "_c1": "sum_duration_mins",  # TODO: proposed for SUM(r.duration_mins)
# and once answered
#     "_c1": "total_mins",  # for SUM(r.duration_mins)
COLUMN_NAMES_START = "COLUMN_NAMES = {"
COLUMN_NAME_LINE = re.compile(r'^    "(?P<key>(?:\w+\.)?_c\d+)": "(?P<name>\w+)",  '
                              r"# (?P<todo>TODO: proposed )?for (?P<what>.+)$")
COLUMN_NAMES_COMMENT = (
    "# Each column this table's Hive gives no name of its own, a Decision, keyed by the name",
    "# Hive gives it: _c0, _c1 and so on by its place in its SELECT, counted from 0, for a",
    "# calculation with no AS, such as SUM(r.duration_mins), or the _c name of the column it",
    '# reads, such as _c1 for c._c1. "_c1" is one its query gives, and "run_counts._c1" one',
    "# its CTE or sub-query run_counts gives, a name read only inside this table's Hive, which",
    '# may be the same as another CTE\'s. Answer "columns" in the decisions cell, such as',
    '# {"_c1": "total_mins"}, or {"_c1": "proposed"} to keep the name proposed. Once each is',
    "# answered, its name is written everywhere the table's logic gives or reads the column.",
)
# A table's name proposed for a workbook's final, as a Conversion writes it in the table's
# Table reference above its Aliases, open while it holds TODO: (Toolbox 8.9), such as
#     NAME = "pivot"  # TODO: proposed for PivotTable1 of runs.xlsx
NAME_LINE = re.compile(r'^NAME = "(?P<name>[a-z0-9_]*)"  # (?P<todo>TODO: )?(?:proposed )?'
                       r"(?P<what>.*)$")
NAME_COMMENT = (
    "# The name of this table, proposed for its final in the workbook. Answer \"name\" in the",
    '# decisions cell: "proposed" keeps it; a name of your own renames this table, and its',
    "# Total Row's table, if it has one, with it.",
)
# The database table each source a workbook's final reads samples, a Table of typed rows or a
# plain range, proposed from its name, a line each in SOURCES, open while it holds TODO:
# (Toolbox 8.9, tickets 07 and 20), such as
#     "ops.table1": "ops.table1",  # TODO: proposed: the database table Table1 of runs.xlsx
#     samples (the comment on one line)
#     "ops.runs": "ops.runs",  # TODO: proposed: the database table Runs!A1:F10 samples
SOURCES_START = "SOURCES = {"
SOURCE_LINE = re.compile(r'^    "(?P<proposed>[\w.]+)": "(?P<table>[\w.]+)",  '
                         r"# (?P<todo>TODO: proposed: )?the database table (?P<what>.+) "
                         r"samples$")
SOURCES_COMMENT = (
    "# The database table each Table or range of the workbook it reads samples, proposed from",
    "# its name, which needn't be the one your warehouse gives it. Answer \"sources\" in the",
    '# decisions cell with the table it samples, in any database, such as {"ops.table1":',
    '# "ops.job_runs"}, or {"ops.table1": "proposed"} to keep it.',
)


class PivotFilterAnswer(StrEnum):
    """Each answer a Pivot filter's Decision takes (Toolbox 8.9): keep the filter as
    converted, the selection alone; or keep every value, by folding its column into what one
    row is, by writing one batch per value, each run its value, into a Partition of its own,
    or by making a table per value. "proposed" answers KEEP."""

    KEEP = "keep"
    FOLD = "fold"
    BATCH = "batch"
    TABLES = "tables"


# Each Pivot filter of the PivotTable a table was made from, by its field, a line each in
# PIVOT_FILTERS, kept as converted and open while it holds TODO: (Toolbox 8.9), such as
#     "status": "keep",  # TODO: proposed: the slicer on status keeps FAILED and SUCCESS. ...
PIVOT_FILTERS_START = "PIVOT_FILTERS = {"
PIVOT_FILTER_LINE = re.compile(r'^    (?P<field>"(?:[^"\\]|\\.)*"): '
                               rf'"(?P<answer>{"|".join(PivotFilterAnswer)})",  '
                               r"# (?P<todo>TODO: proposed: )?(?P<what>.+)$")
PIVOT_FILTERS_COMMENT = (
    "# What the PivotTable this table was made from leaves out: each Pivot filter, by its",
    '# field, a Decision. Answer "pivot_filters" in the decisions cell: "keep" keeps the',
    '# selection as converted; "fold", "batch" or "tables" keeps every value instead, as its',
    "# checklist says.",
)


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


# A Saved table's kind, Rebuilt or History, a line of its Table reference above its Aliases,
# as convert and new_table write it, open while it holds TODO: (Toolbox 8.10), its proposal and
# why in the comment, or why nothing is proposed, such as
#     KIND = "history"  # TODO: proposed history: its INSERT OVERWRITE replaces each ...
#     KIND = None  # TODO: nothing proposed: its INSERT OVERWRITE fills Partitions from ...
# Answered, its TODO is ANSWERED_KIND and the rest kept, so check() never lists it as a line
# marked # proposed; what was proposed is said as accepted or answered in place of (ticket 16,
# so the comment reads as one state), as in
#     KIND = "history"  # answered, accepting the proposed history: its INSERT OVERWRITE ...
#     KIND = "rebuilt"  # answered, in place of the proposed history: its INSERT OVERWRITE ...
#     KIND = "history"  # answered, nothing proposed: its INSERT OVERWRITE fills dt from ...
# A line written before ticket 16 says "answered, proposed history: ...", which it still reads.
# This line is the one place a table's kind is stored; table_kind reads it.
ANSWERED_KIND = "answered, "
ACCEPTING = "accepting the "
IN_PLACE_OF = "in place of the "
_ANSWERED = rf"{ANSWERED_KIND}(?:{ACCEPTING}|{IN_PLACE_OF})?"
NOTHING_PROPOSED = "nothing proposed"
_EACH_KIND = "|".join(TableKind)
KIND_LINE = re.compile(rf'^KIND = (?P<value>"(?:{_EACH_KIND})"|None)  '
                       rf"# (?:(?P<todo>TODO: )|{_ANSWERED})"
                       rf"(?P<what>(?:proposed (?P<proposal>{_EACH_KIND})|{NOTHING_PROPOSED}): "
                       r"(?P<why>.+))$")
KIND_COMMENT = (
    '# Rebuilt or History: "rebuilt" if each write replaces the whole table; "history" if',
    "# each write keeps the rows already there, adding rows or replacing some, such as one",
    "# day's Partition, so the table needs its past rows loaded first, its Seed. Answer",
    '# "kind" in the decisions cell: "proposed" accepts the kind proposed below.',
)
# The decisions cell's answer for every table its Workflow's notebook names, beside each
# table's own (Toolbox 8.4), and the kinds it answers, each by its name there: "proposed" for
# the Key, accepting each table's proposed one (8.5), the limits of the seed's copy, Script
# tags, and the kind, Rebuilt or History, or "proposed", accepting each table's proposed one
# (8.10). A location is placed under its Database's location_root, a Database setting (8.5).
# How a History table's write adds its rows, a line of its Table reference after its KIND, as
# convert and new_table write it (Toolbox 8.10, ticket 12): the write proposed from its write
# and why, made and marked # proposed, as a proposed Key and Seed are, so it blocks nothing; or,
# with none, why nothing is, open while it holds TODO:, as in
#     WRITE = "append"  # proposed append: its INSERT INTO adds every row it gives
#     WRITE = None  # TODO: nothing proposed: its INSERT OVERWRITE writes the whole table ...
# Answered, it is marked ANSWERED_KIND, what was proposed kept, said as a KIND line says it, so
# check() never lists it as a line marked # proposed. A Rebuilt table has none. This line is
# the one place a table's write is stored; table_write reads it.
_EACH_WRITE = "|".join(TableWrite)
WRITE_START = "WRITE = "
WRITE_LINE = re.compile(rf'^WRITE = (?P<value>"(?:{_EACH_WRITE})"|None)  '
                        rf"# (?:(?P<todo>TODO: )|{_ANSWERED})?"
                        rf"(?P<what>(?:proposed (?P<proposal>{_EACH_WRITE})|"
                        rf"{NOTHING_PROPOSED}): (?P<why>.+))$")
WRITE_COMMENT = (
    '# How each write adds its rows: "append" adds every row it gives; "replace_partition"',
    '# replaces each Partition its rows land in; "new_rows" adds only the rows the table',
    "# doesn't hold yet, leaving out a row identical to one it holds; \"newest_version\"",
    "# keeps, for each Key, only the row with the highest Version column, which a VERSION line",
    '# names under it. The one proposed below is kept unless you answer "write" in the',
    "# decisions cell, which writes it into the Table notebook's write() too. A Rebuilt table",
    "# has none.",
)
# The Version column of a Newest-version write, a line of its Table reference after its
# WRITE (Toolbox 8.11, ticket 03): the column proposed and why, made and marked # proposed, as
# convert writes it beside the write it proposes; or, answered, marked ANSWERED_KIND as a
# WRITE line is, as write_decisions writes it, adding it where "write": "newest_version" is
# answered with the "version" beside it; or, with none, open while it holds TODO:. Only a
# table whose write is "newest_version" has one, as in
#     VERSION = "version_n"  # proposed version_n: its write keeps the row with the highest ...
# This line is the one place a table's Version column is stored; table_version reads it.
VERSION_START = "VERSION = "
VERSION_LINE = re.compile(rf'^VERSION = (?P<value>"\w+"|None)  '
                          rf"# (?:(?P<todo>TODO: )|{_ANSWERED})?"
                          rf"(?P<what>(?:proposed (?P<proposal>\w+)|{NOTHING_PROPOSED}): "
                          r"(?P<why>.+))$")
VERSION_COMMENT = (
    "# The Version column of its Newest-version write: for each Key, each write keeps only the",
    '# row where this column is highest. To use another column, answer "version" in the',
    "# decisions cell.",
)
ALL_TABLES = "all_tables"
SEED = "seed"
# The decisions cell's answer that leaves out the table of a script's Final query, its last
# query, or keeps it (Toolbox 8.10, ticket 11): False leaves it out, True keeps it. Never open,
# as a table no answer leaves out is kept, it is written into the batch's record, not a line.
KEEP = "keep"
# The decisions cell's answer that names the Original of a Final query's table, the table its
# rows are stored in outside its script, such as "ops.job_history" (Toolbox 8.10, ticket 13),
# or None for none. Never open, and none is proposed: it is written into the batch's record,
# where every Original is, not a line.
ORIGINAL = "original"
# The decisions cell's answer that picks the Partition of a Final query's table (Toolbox 8.10,
# ticket 15): a column the Final query gives, such as "dt", or a list of them in order, or None
# for none. Never open: it is written into the table's partitioned_by= line, or proposed there
# from a partitioned Original, made and marked # proposed, as a Key proposed from a query is.
PARTITION = "partition"
_PARTITION_PROPOSED = ('  # proposed: {why}; answer "partition" in the decisions cell to '
                      "change it")
_PARTITIONED_BY_LINE = re.compile(r"^    partitioned_by=\[[^\]]*\],(?P<comment>.*)$")
_COLUMNS_START = "    columns={"
_COLUMNS_END = "    },"
_COLUMN_LINE = re.compile(r'^        "(?P<name>[^"]+)":')
ALL_TABLES_ANSWERS = (ANSWERS[KEY], SEED, ANSWERS[TAG], ANSWERS[TABLE_KIND],
                      ANSWERS[TABLE_WRITE])
# What a line still to decide holds.
OPEN = re.compile(r"TODO:|<[A-Z][A-Z_]*>")
PLACEHOLDER_WORD = re.compile(r"<[A-Z][A-Z_]*>")
# A column's line in columns={...}, such as         "team": "string",
COLUMN_LINE = re.compile(r'^        "(?P<column>[^"]+)": "(?P<type>[^"]*)",')
# A Script tag's line in TAGS = {...}, as converting.tags_block writes it, such as
#     "PERIOD_END": "'2026-10-31'",  # bare, at daily.hql, line 4. Answer it with ...
# in three parts: its NAME and its value, each a Python string; and its comment, which says
# whether the tag stands bare or inside quotes, and where it first stands in the scripts.
_TAG_NAME = r'(?P<name>"(?:[^"\\]|\\.)*")'
_TAG_VALUE = r"(?P<value>.*?)"
_TAG_COMMENT = (r"(?P<comment># (?P<how>bare|inside quotes)(?:, at (?P<where>.*?))?\. "
                r"Answer .*)")
TAG_LINE = re.compile(f"^    {_TAG_NAME}: {_TAG_VALUE},  {_TAG_COMMENT}$")
# The answer a tag's comment proposes, as Python, at its end, and the call that writes it
# first, where it is a Run value project.new_run_value writes (Toolbox 8.9), as in
#     ... Answer it with the value each write inserts; proposed: hivevar("STATUS", ...)
TAG_PROPOSED = "; proposed: "
TAG_PROPOSAL = re.compile(rf"{re.escape(TAG_PROPOSED)}(?P<proposal>.+?)"
                          r"(?:, from (?P<set_up>project\.new_run_value\(.*\)))?$")
# The line a pasted DECISIONS needs above it for a Hivevar it proposes.
PROPOSED_HIVEVAR_IMPORT = "from sqlglot_composer import hivevar  # for a Hivevar proposed below"
# What a Conversion writes after a column whose type nothing told it.
GUESSED = "  # TODO: guessed: nothing told its type"
# What new_table's Table reference holds for a Saved table's columns, until
# project.reference_from_logic writes them from its logic.
COLUMNS = "<COLUMNS>"
# The line TAGS starts on in a Table reference, and the mark on the line above TAGS or SEED
# that imports a Run value's function for them (Toolbox 8.4).
TAGS_START = "TAGS = {"
# A Table reference's seed limits, SEED, and the line they start on: which past rows its Seed
# loads (Toolbox 8.4, for a table that reads itself; 8.10, for every History table). Since
# 8.10 convert and new_table write it for each table with a KIND line, its proposal and why in
# the comment, or why nothing is proposed, open, as in
#     SEED = {"months": 1}  # proposed: dt holds dates in mart.team_fails, its Original
#     SEED = {}  # TODO: nothing proposed: no partition column of mart.x holds dates alone
# and an answer writes the line again, with no comment. Its comment never holds a brace.
SEED_START = "SEED = {"
SEED_LINE = re.compile(r"^SEED = (?P<value>\{.*\})(?:  # (?:TODO: )?(?P<what>(?:proposed|"
                       r"nothing proposed): (?P<why>[^{}]+)))?$")
# The months form of a seed limit (Toolbox 8.10): {"months": N} loads N calendar months back
# from the newest Partition its source holds, both ends included, on the partition column
# whose every value is a date.
MONTHS = "months"
SEED_COMMENT = (
    "# The Seed: if this is a History table, the past rows loaded once, before its first",
    '# write. Answer "seed" in the decisions cell: {"months": 1} loads one month back from',
    "# the newest Partition, by the partition column whose every value is a date; or, by",
    "# partition column, a date: that day or later; any other value: that value alone; a range",
    '# {"from": ..., "to": ...}; or a list, those values alone; {} loads every Partition. A',
    "# Rebuilt table has no Seed.",
)
# The answer seed_block proposes where a partition column holds dates alone: one month.
PROPOSED_MONTHS = {MONTHS: 1}
RUN_VALUE_MARK = "  # a Run value, for TAGS or SEED"
# The import above TAGS while it holds a Hivevar (Toolbox 8.7), and how each one's value
# starts in TAGS.
HIVEVAR_IMPORT = "from sqlglot_composer import hivevar  # for a Hivevar in TAGS"
HIVEVAR_CALL = "hivevar("
RUN_VALUE_IMPORT = re.compile(
    rf"from [\w.]+ import (?P<function>\w+){re.escape(RUN_VALUE_MARK)}")
# A location= line no one has filled in, its TODO taken off or not.
NO_LOCATION = "location=None,"
# What a Conversion writes after the Key it worked out of a table's query: a Decision made,
# which an answer in the decisions cell may still change while the line keeps this mark.
PROPOSED = ('  # proposed from its query; if it is wrong, answer "key" in the decisions '
            "cell")
# The same, after the Key project.reference_from_logic worked out of a table's logic, for a
# table new_table made with no query.
PROPOSED_FROM_LOGIC = ('  # proposed from its logic; if it is wrong, answer "key" in the '
                       "decisions cell")
# What project.add_references writes on a key= line for the Key it worked out of a table's
# rows and checked with check_key (Toolbox 8.5): a Decision still open, its proposal in the
# comment, until an answer accepts it, as in
#     key=None,  # TODO: proposed ["run_id"], checked: accept it in the decisions cell
PROPOSED_FROM_ROWS = "  # TODO: proposed "
# What follows the Key a Pivot filter's answer proposes again, still open, where the Key you
# answered no longer fits what one row is (Toolbox 8.9), as in
#     key=None,  # TODO: proposed ["job_id", "status"] from its query, as its Pivot ...
KEY_FROM_QUERY = "query"
# A key= line holding a Key, as an answer writes it, or by hand.
_ANSWERED_KEY = re.compile(r"^    key=(?P<value>.*?),(?:  #.*)?$")
PROPOSED_FROM_QUERY_AGAIN = (" from its query, as its Pivot filters' answers changed what one "
                             "row is: accept it in the decisions cell")
_PROPOSED_IN_COMMENT = re.compile(r"# TODO: proposed (?P<key>\[[^\]]*\])")
_KEY_VALUE = re.compile(r"^\s*key=(?P<value>.*?),  #")
# A line the Toolbox proposed and that is made, which check() names until it is accepted: a
# Key from a table's query or its logic, or a Table reference's first line or does_not_add_up=
# that project.add_references proposed (Toolbox 8.5).
PROPOSED_MARK = re.compile(r"#\s*proposed\b")
# The answer, under "all_tables" or a table's own name, that accepts each table's proposed
# Key as it is, written as if typed.
ACCEPT_PROPOSED = "proposed"
# A Table reference's first line, what one row is, as write_table_reference leaves it to
# fill in, and the mark after it once project.add_references proposed it from the Key.
ROW_TODO = "TODO: say in one line what one row is."
PROPOSED_ROW = "  # proposed from its Key"


@dataclass(frozen=True)
class Decision:
    """One open Decision: its table, its kind, and what it is about: a guessed type's column,
    a tag's NAME, a placeholder's <...>, or a Key's proposal; and, for a tag, where it is in
    the scripts, such as "daily.hql, line 4", when its line says, whether it stands inside
    quotes, and the answer proposed for it, as Python, where one is (Toolbox 8.9); for a Key,
    "query" where its proposal is from its query, made again."""

    table: str
    kind: str
    subject: str = ""
    where: str = ""
    quoted: bool = False
    proposal: str = ""
    set_up: str = ""

    def question(self) -> str:
        """What it asks of you, as check() names it."""
        if self.kind == LOCATION:
            return "location: the folder its files go in"
        if self.kind == KEY:
            return key_question(self.subject, self.where)
        if self.kind == GUESSED_TYPE:
            return f'types: {self.subject}\'s type, written "string" as a guess'
        if self.kind in LINE_KINDS:
            return self._named_question()
        if self.subject == COLUMNS:
            return (f"{COLUMNS}, which project.reference_from_logic writes from its logic, "
                    "once that runs")
        return f"{self.subject}, to fill in by hand"

    def _named_question(self) -> str:
        """What a Decision about a named thing asks: a Script tag's value, a table's name
        proposed, the database table a range samples, or a Pivot filter's answer."""
        if self.kind == TAG:
            return tag_question(self.subject, self.quoted, self.where, self.proposal)
        if self.kind == COLUMN_NAME:
            return (f"columns: {self.subject}, the column {self.where}, which has no name but "
                    f"the one Hive gives it: keep the name proposed, {self.proposal}, with "
                    '"proposed", or answer a name of your own')
        if self.kind == NAME:
            return (f'name: {self.subject}, proposed {self.where}: keep it with "proposed", '
                    "or answer a name of your own, which renames the table")
        if self.kind == PIVOT_FILTER:
            return (f"pivot_filters: {self.subject}, a Pivot filter. {_sentence(self.where)}. "
                    f'Answer "{PivotFilterAnswer.KEEP}" to keep its selection as converted, '
                    f'or "{PivotFilterAnswer.FOLD}", "{PivotFilterAnswer.BATCH}" or '
                    f'"{PivotFilterAnswer.TABLES}" to keep every value instead, as its '
                    "checklist says")
        if self.kind in (TABLE_KIND, TABLE_WRITE, TABLE_VERSION, SEED_LIMIT):
            return self._table_question()
        return (f"sources: {self.subject}, proposed as the database table {self.where} "
                'samples: keep it with "proposed", or answer the table it samples')

    def _table_question(self) -> str:
        """What a Decision about the whole table asks (Toolbox 8.10): its kind, how a History
        table's write adds its rows, or which past rows its Seed loads."""
        if self.kind == TABLE_KIND:
            return kind_question(self.subject, self.where)
        if self.kind == TABLE_WRITE:
            return write_question(self.where)
        if self.kind == TABLE_VERSION:
            return version_question(self.where)
        return seed_question(self.where, self.proposal)


def _sentence(text: str) -> str:
    """Text as a sentence starts: its first letter in capitals."""
    return text[:1].upper() + text[1:]


def kind_question(proposal: str, why: str) -> str:
    """What a table's kind asks, as check() names it: to accept `proposal`, "rebuilt" or
    "history", proposed from its write, saying why; or, with none, to answer it, saying why
    nothing was proposed. `why` is its KIND line's comment after "proposed <kind>: " or
    "nothing proposed: "."""
    answer = (f'"{TableKind.REBUILT}" if each write replaces the whole table, '
              f'"{TableKind.HISTORY}" if it keeps the rows already there')
    if proposal:
        return (f"kind: proposed a {_kind_words(proposal)}, as {why}: accept it with "
                f'"{ACCEPT_PROPOSED}", or answer {answer}')
    return f"kind: Rebuilt or History table, nothing proposed, as {why}: answer {answer}"


def seed_question(why: str, proposal: str = "") -> str:
    """What an open seed limit asks, as check() names it: which past rows a History table's
    Seed loads, saying why nothing was proposed, or, as project.upgrade() asks it of a table
    written before 8.10, the limit proposed, as Python, and why (Toolbox 8.10). `why` is its
    SEED line's comment after "nothing proposed: " or "proposed: "."""
    forms = ('{"months": 1}, one calendar month back from the newest Partition, where a '
             "partition column's every value is a date; or, by partition column, a date, "
             'that day or later, such as {"dt": "2026-09-01"}, any other value, that value '
             'alone, a range {"from": ..., "to": ...} or a list; or {} for every Partition')
    if proposal:
        return (f"seed: which past rows its Seed loads, proposed {proposal}, as {why}: "
                f"answer it to accept it, or answer {forms}")
    return ("seed: which past rows its Seed loads, if it is a History table, nothing "
            f"proposed, as {why}: answer {forms}")


def seed_proposal(line: str) -> str:
    """The seed limits an open SEED line proposes, as Python, such as '{"months": 1}', as
    project.upgrade() writes one for a History table that had none; "" for one with nothing
    proposed, or one made."""
    found = SEED_LINE.match(line)
    if found is None or not is_open(line) or not (found["what"] or "").startswith("proposed"):
        return ""
    return found["value"]


# What each write a History table may have does, as check()'s question and DECISIONS say it.
_WRITE_ANSWERS = (f'"{TableWrite.APPEND}" to add every row each write gives, '
                  f'"{TableWrite.REPLACE_PARTITION}" to replace each Partition its rows land '
                  f'in, "{TableWrite.NEW_ROWS}" to add only the rows the table '
                  f"doesn't hold yet, or \"{TableWrite.NEWEST_VERSION}\" to keep, for each "
                  "Key, "
                  'only the row with the highest Version column, its "version" answered beside '
                  "it")


def write_question(why: str) -> str:
    """What a History table's write with nothing proposed asks, as check() names it: to answer
    it, saying why nothing was proposed, `why`, its WRITE line's comment after
    "nothing proposed: ". A write proposed is made, so it asks nothing."""
    return (f"write: how each write adds its rows, if it is a History table, nothing proposed, "
            f"as {why}: answer {_WRITE_ANSWERS}")


def version_question(why: str) -> str:
    """What a Newest-version write's Version column with nothing proposed asks, as check()
    names it (Toolbox 8.11, ticket 03), saying why nothing was proposed, `why`."""
    return (f"version: the Version column of its Newest-version write, nothing proposed, as "
            f"{why}: answer the column whose highest value marks the newest version of a row "
            'with the same Key, such as "version_n"')


def _kind_words(kind: str) -> str:
    """A kind as the glossary names it: "Rebuilt table" or "History table"."""
    return f"{_sentence(kind)} table"


def key_question(proposal: str, made_from: str = "") -> str:
    """What an open Key's Decision asks, as check() names it: to accept its proposal, as
    Python, when the Toolbox proposed one, checked on the table's rows or, `made_from` "query",
    worked out of its query again, as a Pivot filter's answer changed what one row is; or else
    to answer it."""
    answer = "the columns whose values name one row, or None when none do"
    if proposal and made_from == KEY_FROM_QUERY:
        return (f"key: proposed {proposal} from its query, as its Pivot filters' answers "
                f"changed what one row is: accept it, or answer {answer}")
    if proposal:
        return (f"key: proposed {proposal}, which check_key found holds: accept it, or "
                f"answer {answer}")
    return f"key: {answer}"


@dataclass
class Answered:
    """A Table reference's text once answers are written into it: each answer written, by its
    name in the cell, and a line naming each answer left unwritten, and why."""

    text: str
    written: list[str] = field(default_factory=list)
    unwritten: list[str] = field(default_factory=list)
    # A line for each tag answered before whose answer this one changed.
    changed: list[str] = field(default_factory=list)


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


def kind_of(line: str) -> str:
    """The kind of Decision a line is, open or made, or "" for a line that is none."""
    stripped = line.strip()
    if stripped.startswith("location="):
        return LOCATION
    if stripped.startswith("key="):
        return KEY
    if COLUMN_LINE.match(line) and "TODO: guessed" in line:
        return GUESSED_TYPE
    for kind, read in LINE_KINDS.items():
        if read.line.match(line):
            return kind
    if PLACEHOLDER_WORD.search(line):
        return PLACEHOLDER
    return ""


def is_open(line: str) -> bool:
    """Whether a line is a Decision still to make: it holds a TODO: or a <...>, it is a
    location= left None, or it is a Script tag's line in TAGS still holding the tag itself,
    <PARM="NAME"/>; a comment is none, as the Aliases' examples are."""
    if line.strip().startswith("#"):
        return False
    if kind_of(line) == TAG:
        return _tag_value_of(line) == f'<PARM="{tag_name_of(line)}"/>'
    return bool(OPEN.search(line)) or line.strip().startswith(NO_LOCATION)


def _tag_value_text(line: str) -> str:
    """A tag line's value as written: Hive text in quotes, or a Run value's function's
    name."""
    return TAG_LINE.match(line)["value"]


def _tag_answer_shown(line: str) -> str:
    """A tag line's answer as a report says it: the Hive text, or a Run value's function's
    name."""
    value = _tag_value_of(line)
    return value if isinstance(value, str) else _tag_value_text(line)


def _with_run_value_imports(text: str, answer: dict[str, object]) -> str:
    """A Table reference's text with an import above TAGS, or above SEED, for each Run value's
    function its TAGS or SEED names, a Hivevar's default among them, and none for one they no
    longer name; and the import of hivevar while TAGS holds a Hivevar, and none once it
    doesn't."""
    functions = [*_functions_in(answer.get(ANSWERS[TAG])), *_functions_in(answer.get(SEED))]
    lines = text.split("\n")
    values = [_tag_value_text(line) for line in lines if kind_of(line) == TAG]
    named = set(values)
    hivevars = [value for value in values if value.startswith(HIVEVAR_CALL)]
    for value in hivevars:
        named |= set(re.findall(r"\w+", value))
    seed_line = _seed_line_number(lines)
    if seed_line is not None:
        named |= set(re.findall(r"\w+", lines[seed_line]))
    lines = [line for line in lines if not _is_unused_import(line, named, bool(hivevars))]
    imports = [run_value_import(function) for function in functions]
    if hivevars:
        imports.append(HIVEVAR_IMPORT)
    for imported in imports:
        starts = [number for number, line in enumerate(lines)
                  if line.startswith((TAGS_START, SEED_START.removesuffix("{")))]
        if imported not in lines and starts:
            at = starts[0]
            while at > 0 and lines[at - 1].startswith("#"):  # above TAGS' own comment
                at -= 1
            lines.insert(at, imported)
    return "\n".join(lines)


def _functions_in(value: object) -> list[Callable[..., object]]:
    """Each function an answer holds, however deep in its dicts and lists, a Hivevar's default
    among them."""
    if callable(value):
        return [value]
    if _is_hivevar(value):
        return _functions_in(value.default)
    parts: list[object] = []
    if isinstance(value, dict):
        parts = list(value.values())
    elif isinstance(value, (list, tuple)):
        parts = list(value)
    functions = []
    for part in parts:
        functions += _functions_in(part)
    return functions


def _is_hivevar(value: object) -> bool:
    """Whether a tag's answer is a Hivevar, as hivevar(...) makes one (Toolbox 8.7)."""
    # tables.py imports this file, and run_values.py imports tables.py: it is read here.
    from .core.run_values import Hivevar

    return isinstance(value, Hivevar)


def seed_line(text: str) -> str | None:
    """A Table reference's SEED line, or None when it has none."""
    lines = text.split("\n")
    number = _seed_line_number(lines)
    return None if number is None else lines[number]


def with_run_value_imports_kept(text: str, kept_from: str) -> str:
    """A prod copy's Table reference text with each Run value's import of `kept_from`, the one
    promoted before, whose function its TAGS or SEED names, and none it no longer names."""
    lines = text.split("\n")
    imported = [line for line in kept_from.split("\n") if line.endswith(RUN_VALUE_MARK)]
    starts = [number for number, line in enumerate(lines)
              if line.startswith((TAGS_START, SEED_START.removesuffix("{")))]
    if starts:
        lines[starts[0]:starts[0]] = [line for line in imported if line not in lines]
    return _with_run_value_imports("\n".join(lines), {})


def _seed_line_number(lines: list[str]) -> int | None:
    """Where a Table reference's SEED line is among its lines, or None when it has none."""
    return _line_number_starting(lines, SEED_START.removesuffix("{"))


def _line_number_starting(lines: list[str], start: str) -> int | None:
    """Where the first of `lines` starting with `start` is, or None when none does."""
    for number, line in enumerate(lines):
        if line.startswith(start):
            return number
    return None


def _answered_seed(line: str, limits: object) -> tuple[str | None, str]:
    """A SEED line written with its answer's seed limits, its comment taken off, and the
    answer's name; None for no answer, as for a table that has no SEED line."""
    if not isinstance(limits, dict):
        return None, ""
    return SEED_START.removesuffix("{") + seed_python(limits), SEED


def seed_block(proposal: dict[str, object] | None, why: str) -> list[str]:
    """The lines of a table's seed limits, as convert and new_table write them into its Table
    reference beside its kind (Toolbox 8.10): the limits proposed and why, made and marked
    # proposed, or, with none, why nothing is, an open Decision. `why` holds no brace."""
    if proposal is None:
        return [*SEED_COMMENT, f"SEED = {{}}  # TODO: {NOTHING_PROPOSED}: {why}"]
    return [*SEED_COMMENT, f"SEED = {seed_python(proposal)}  # proposed: {why}"]


def write_block(proposal: TableWrite | None, why: str, *, answered: bool = False) -> list[str]:
    """The lines of a History table's write, as convert and new_table write them into its Table
    reference after its kind (Toolbox 8.10, ticket 12): the write proposed from its write and
    why, made and marked # proposed, as its write() does it already; or, with none, why nothing
    is, an open Decision. With `answered`, as project.upgrade() writes it for a History table
    written before 8.10 (ticket 14), a write proposed is written in as answered, as kind_block
    writes a kind; one with none stays open."""
    if proposal is None:
        return [*WRITE_COMMENT, f"WRITE = None  # TODO: {NOTHING_PROPOSED}: {why}"]
    if answered:
        return [*WRITE_COMMENT,
                f'WRITE = "{proposal}"  # {ANSWERED_KIND}{ACCEPTING}proposed {proposal}: {why}']
    return [*WRITE_COMMENT, f'WRITE = "{proposal}"  # proposed {proposal}: {why}']


def version_block(proposal: str | None, why: str, *, answered: bool = False) -> list[str]:
    """The lines of a Newest-version write's Version column, written into its Table reference
    after its WRITE (Toolbox 8.11, ticket 03): the column proposed and why, made and marked
    # proposed, as convert writes it; with `answered`, the column named in the decisions cell,
    as write_decisions writes it with the write beside it; or, with none, why nothing is, an
    open Decision."""
    if proposal is None:
        return [*VERSION_COMMENT, f"VERSION = None  # TODO: {NOTHING_PROPOSED}: {why}"]
    if answered:
        return [*VERSION_COMMENT,
                f'VERSION = "{proposal}"  # {ANSWERED_KIND}{NOTHING_PROPOSED}: {why}']
    return [*VERSION_COMMENT, f'VERSION = "{proposal}"  # proposed {proposal}: {why}']


def _answered_version(line: str, version: object) -> tuple[str | None, str]:
    """A VERSION line written with its answer, a column's name, marked answered as a WRITE
    line is, and the answer's name; None for no answer, or one that isn't a name, which
    project.write_decisions refuses first."""
    if not isinstance(version, str) or not re.fullmatch(r"\w+", version):
        return None, ""
    found = VERSION_LINE.match(line)
    comment = _answered_comment(version, found)
    return f'VERSION = "{version}"  # {comment}', ANSWERS[TABLE_VERSION]


def _answered_write(line: str, write: object) -> tuple[str | None, str]:
    """A WRITE line written with its answer, marked answered in place of its TODO and what was
    proposed kept, and the answer's name; None for no answer, or one that is none of the
    three, which project.write_decisions refuses first. table_answer has turned "proposed"
    into the write proposed already."""
    if write not in tuple(TableWrite):
        return None, ""
    found = WRITE_LINE.match(line)
    return f'WRITE = "{write}"  # {_answered_comment(write, found)}', ANSWERS[TABLE_WRITE]


def _answered_comment(answer: str, found: re.Match[str]) -> str:
    """The comment of a KIND or WRITE line `found` once `answer` is written into it: answered,
    and what was proposed kept, said as accepted where `answer` is it, or answered in place
    of where it isn't, so it reads as one state; "nothing proposed" kept as it is."""
    if found["proposal"] is None:
        return f'{ANSWERED_KIND}{found["what"]}'
    if answer == found["proposal"]:
        return f'{ANSWERED_KIND}{ACCEPTING}{found["what"]}'
    return f'{ANSWERED_KIND}{IN_PLACE_OF}{found["what"]}'


def _without_block(text: str, start: str) -> str:
    """A Table reference's text with no line starting with `start`, its SEED or WRITE line, nor
    the comment above it and the blank line after it: a Rebuilt table has neither."""
    lines = text.split("\n")
    at = _line_number_starting(lines, start)
    if at is None:
        return text
    above = at
    while above > 0 and lines[above - 1].startswith("#"):
        above -= 1
    after = at + 1
    if after < len(lines) and not lines[after].strip():
        after += 1
    return "\n".join([*lines[:above], *lines[after:]])


def _with_blocks_for_its_kind(text: str) -> str:
    """A Table reference's text as its kind, just answered, says of its WRITE and its SEED:
    neither for a Rebuilt table; for a History table that lacks one, as one proposed or
    answered Rebuilt before does, an open one, written above its Aliases."""
    kind = table_kind(text)
    if kind == TableKind.REBUILT:
        for start in (SEED_START.removesuffix("{"), VERSION_START, WRITE_START):
            text = _without_block(text, start)
        return text
    if kind != TableKind.HISTORY:
        return text
    # tables.py imports this file: its heading is read here.
    from .core.tables import ALIASES_HEADING

    was_rebuilt = "it was a Rebuilt table, proposed or answered, which has no"
    blocks = []
    if not has_write_line(text):
        blocks.append(write_block(None, f"{was_rebuilt} write to decide"))
    if _seed_line_number(text.split("\n")) is None:
        blocks.append(seed_block(None, f"{was_rebuilt} Seed"))
    for block in blocks:
        at = text.index(ALIASES_HEADING)
        text = text[:at] + "\n".join(block) + "\n\n" + text[at:]
    return text


def _with_version_for_its_write(text: str, answer: dict[str, object]) -> tuple[str, bool]:
    """A Table reference's text with a VERSION line as its write, just answered, says
    (Toolbox 8.11, ticket 03): added after its WRITE for "newest_version", answered with the
    "version" beside it, where it has none; taken out for any other write. And whether a
    VERSION line was added."""
    write = table_write(text)
    if write != TableWrite.NEWEST_VERSION:
        return _without_block(text, VERSION_START), False
    version = answer.get(ANSWERS[TABLE_VERSION])
    lines = text.split("\n")
    if _line_number_starting(lines, VERSION_START) is not None or not isinstance(version, str):
        return text, False
    at = _line_number_starting(lines, WRITE_START) + 1
    if at < len(lines) and not lines[at].strip():
        at += 1
    block = version_block(version, "named in the decisions cell", answered=True)
    return "\n".join([*lines[:at], *block, "", *lines[at:]]), True


def _with_added_write_answered(text: str, answer: dict[str, object]) -> str | None:
    """A Table reference's text with its WRITE line answered, where an answer of "history" has
    just added it, open, to a table that had none; None where the answer gives no write it
    can write."""
    lines = text.split("\n")
    at = _line_number_starting(lines, WRITE_START)
    if at is None or not is_open(lines[at]):
        return None
    written, _ = _answered_write(lines[at], answer.get(ANSWERS[TABLE_WRITE]))
    if written is None:
        return None
    lines[at] = written
    return "\n".join(lines)


def seed_python(value: object) -> str:
    """Seed limits as a Table reference writes them: text and dates in quotes, numbers as they
    are, and a Run value's function by its name, which an import above SEED brings in."""
    if callable(value):
        return value.__qualname__
    if isinstance(value, dict):
        return "{" + ", ".join(f"{escaped_literal(str(key))}: {seed_python(each)}"
                               for key, each in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(seed_python(each) for each in value) + "]"
    if isinstance(value, datetime.date):
        return escaped_literal(value.isoformat())
    if isinstance(value, str):
        return escaped_literal(value)
    return repr(value)


def seed_answer(answers: dict[str, dict[str, object]], table: str, text: str,
                answer: dict[str, object]) -> dict[str, object]:
    """One table's answer with its seed limits as they apply to it: its own as given, which
    the refusals check first; all_tables' for the partition columns it has, and its months
    form, {"months": N}, for any; none for a table with no SEED line, as a Rebuilt table has
    none."""
    if not isinstance(answer.get(SEED), dict):
        return answer
    partitions = seed_partitions(text)
    own = answers.get(table)
    if partitions is None:
        return {kind: value for kind, value in answer.items() if kind != SEED}
    if isinstance(own, dict) and SEED in own:
        return answer
    limits = {column: limit for column, limit in answer[SEED].items()
              if column in partitions or column == MONTHS}
    return {**answer, SEED: limits}


def seed_partitions(text: str) -> list[str] | None:
    """The partition columns a Table reference's text names, for its seed limits; None when
    it has no SEED, as a Rebuilt table has none, and a table converted before 8.10 that doesn't
    read itself."""
    if not any(line.startswith(SEED_START.removesuffix("{")) for line in text.split("\n")):
        return None
    return partition_columns(text)


def partition_columns(text: str) -> list[str]:
    """The partition columns a Table reference's text names in its partitioned_by=, none where
    it has no such line."""
    found = re.search(r"partitioned_by=\[([^\]]*)\]", text)
    return re.findall(r'"([^"]+)"', found.group(1)) if found else []


def with_partition(text: str, columns: list[str], why: str = "") -> str:
    """A Table reference's text partitioned by `columns`, in order (Toolbox 8.10, ticket 15):
    each moved last in its columns={...}, where Hive keeps a partition column, and its
    partitioned_by= line written under them, marked # proposed and `why` where `why` is given;
    or, where `columns` is empty, its partitioned_by= line taken out, its columns kept in their
    order."""
    lines = [line for line in text.split("\n") if not _PARTITIONED_BY_LINE.match(line)]
    start = lines.index(_COLUMNS_START)
    end = lines.index(_COLUMNS_END, start)
    by_name = {_COLUMN_LINE.match(line)["name"]: line for line in lines[start + 1:end]}
    others = [line for name, line in by_name.items() if name not in columns]
    partitioned_by = []
    if columns:
        comment = ""
        if why:
            comment = _PARTITION_PROPOSED.format(why=why)
        partitioned_by = [f"    partitioned_by={escaped_literal(columns)},{comment}"]
    return "\n".join([*lines[:start + 1], *others, *[by_name[name] for name in columns],
                      _COLUMNS_END, *partitioned_by, *lines[end + 1:]])


def is_partition_proposed(text: str) -> bool:
    """Whether a Table reference's partitioned_by= line is a proposal still, marked # proposed,
    as one proposed from a Final query's Original is until it is answered."""
    for line in text.split("\n"):
        found = _PARTITIONED_BY_LINE.match(line)
        if found:
            return PROPOSED_MARK.search(found["comment"]) is not None
    return False


def _is_unused_import(line: str, named: set[str], holds_a_hivevar: bool) -> bool:
    """Whether a line is an import above TAGS or SEED nothing uses any more: a Run value's of a
    function neither names, or hivevar's when TAGS holds no Hivevar."""
    if line == HIVEVAR_IMPORT:
        return not holds_a_hivevar
    return _is_unused_run_value_import(line, named)


def _is_unused_run_value_import(line: str, named: set[str]) -> bool:
    """Whether a line is an import run_value_import wrote of a function neither TAGS nor
    SEED names any more."""
    found = RUN_VALUE_IMPORT.fullmatch(line)
    return found is not None and found["function"] not in named


def tag_name_of(line: str) -> str:
    """A tag line's NAME, as Python reads its string."""
    return ast.literal_eval(TAG_LINE.match(line)["name"])


def _tag_value_of(line: str) -> object:
    """The value a tag line holds, as Python reads it, or None when it doesn't read."""
    try:
        return ast.literal_eval(TAG_LINE.match(line)["value"])
    except (ValueError, SyntaxError):
        return None


def tag_names(text: str) -> list[str]:
    """The NAME of each Script tag a Table reference's text holds in its TAGS, answered or
    not."""
    return [tag_name_of(line) for line in code_of(text).split("\n") if kind_of(line) == TAG]


def _tag_is_quoted(line: str) -> bool:
    """Whether a tag line's comment says its tag stands inside quotes."""
    return TAG_LINE.match(line)["how"] == "inside quotes"


def tag_question(name: str, quoted: bool, where: str = "", proposal: str = "") -> str:
    """What a Script tag's Decision asks, as check() names it: its NAME, the answer proposed
    for it, where one is, then tag_hint's."""
    if proposal:
        return (f"tags: {name}, proposed {proposal}: accept it, or answer another, "
                f"{tag_hint(quoted, where)}")
    return f"tags: {name}, {tag_hint(quoted, where)}"


def tag_proposal(line: str) -> str:
    """The answer a Script tag's line in TAGS proposes, as Python, such as
    hivevar("STATUS", default="FAILED"), or "" where it proposes none (Toolbox 8.9)."""
    found = TAG_PROPOSAL.search(TAG_LINE.match(line)["comment"])
    return found["proposal"] if found else ""


def tag_set_up(line: str) -> str:
    """The call a Script tag's proposal needs run first, such as project.new_run_value(...),
    which writes the Run value it names; "" where it needs none."""
    found = TAG_PROPOSAL.search(TAG_LINE.match(line)["comment"])
    if found is None or found["set_up"] is None:
        return ""
    return found["set_up"]


def tag_proposal_comment(proposal: str, set_up: str = "") -> str:
    """What a Script tag's line in TAGS says after how its answer is written, proposing an
    answer, and the call it needs run first, where it needs one."""
    if set_up:
        return f"{TAG_PROPOSED}{proposal}, from {set_up}"
    return f"{TAG_PROPOSED}{proposal}"


def _proposals_set_up(still_open: list[Decision]) -> list[str]:
    """The lines a pasted DECISIONS needs above it for each answer it proposes: the import of
    hivevar for a Hivevar, and, for a Run value, the call that writes it and its import."""
    lines = []
    for decision in still_open:
        if decision.set_up:
            function = decision.proposal
            lines += [decision.set_up,
                      f"from building_blocks.run_values import {function}  # its Run value"]
        elif decision.proposal.startswith(HIVEVAR_CALL):
            lines.append(PROPOSED_HIVEVAR_IMPORT)
    return list(dict.fromkeys(lines))


def tag_hint(quoted: bool, where: str = "") -> str:
    """How a Script tag's answer is written, saying where it stands: a bare tag's with the
    value's own quotes, a quoted one's with none."""
    at = f" at {where}" if where else ""
    if quoted:
        return f'inside quotes{at}: the value with no quotes, such as "failed"'
    return (f"bare{at}: the value with its own quotes, such as \"'2026-10-31'\", or a number, "
            'such as "5"')


def tag_answer_problem(value: object, quoted: bool) -> str | None:
    """Why a tag's answer can't be written where the tag stood, or None when it can: it must
    be Python text, not <FILL IN>, a Run value's function a Table reference can import
    (run_value_problem), or a Hivevar whose default is either; a bare tag's text is one value
    of a kind a program puts there (writing.tag_value_problem), and a quoted tag's has no
    quotes of its own."""
    if is_left_to_fill_in(value):
        return still_to_fill_in("its answer")
    if callable(value):
        return run_value_problem(value)
    if _is_hivevar(value) and callable(value.default):
        return run_value_problem(value.default)
    if _is_hivevar(value):
        return _text_answer_problem(value.default, quoted)
    if not isinstance(value, str):
        return (f"is given {value!r}, a Python {type(value).__name__}: give the Hive as Python "
                "text, such as \"'2026-10-31'\" or \"5\" (a date typed with no quotes is "
                "a subtraction to Python)")
    return _text_answer_problem(value, quoted)


def _text_answer_problem(value: str, quoted: bool) -> str | None:
    """Why a tag's answer given as text can't be written where the tag stood, or None when it
    can."""
    if not value.strip():
        return "is given empty text: give the Hive the program put where the tag stood"
    if not quoted:
        return _bare_answer_problem(value)
    return _quoted_answer_problem(value)


def _quoted_answer_problem(value: str) -> str | None:
    """Why a quoted tag's answer, text not empty, can't stand where the tag stood, or None when
    it can: it has no quotes of its own."""
    if len(value) > 1 and value.startswith("'") and value.endswith("'"):
        return (f"stands inside quotes already, so its answer has none: answer "
                f"{escaped_literal(value[1:-1])}")
    return None


def run_value_problem(function: object) -> str | None:
    """Why a function can't answer a Decision as a Run value, or None when it can: it must be
    a function of a file of the Project's, such as building_blocks/run_values.py, so a Table
    reference can import it by its module and name."""
    module = getattr(function, "__module__", None) or ""
    name = getattr(function, "__qualname__", "") or ""
    if module in ("__main__", "builtins") or not module or "<" in name or "." in name:
        shown = name or repr(function)
        return (f"is given {shown}, a function a Table reference can't import: write it in a "
                "file of the Project's, such as building_blocks/run_values.py, import it in "
                "the decisions cell, and answer with it")
    return None


def run_value_import(function: Callable[..., object]) -> str:
    """The line a Table reference imports a Run value's function by, marked as one."""
    return f"from {function.__module__} import {function.__qualname__}{RUN_VALUE_MARK}"


def _bare_answer_problem(value: str) -> str | None:
    """Why a bare tag's answer, text not empty, can't stand where the tag stood, or None when
    it can, as writing.tag_value_problem says."""
    problem = tag_value_problem(value)
    if problem is None:
        return None
    return f"stands bare, so {problem}"


def open_decisions(text: str, table: str, kinds: tuple[str, ...] = KINDS) -> list[Decision]:
    """Each Decision of `kinds` a Table reference's text leaves open, top to bottom: a seed
    limit and a write only while the table isn't a Rebuilt table, answered or proposed, which
    has no Seed and no write to decide."""
    still_open = []
    rebuilt = (table_kind(text) or proposed_kind(text)) == TableKind.REBUILT
    # A Version column waits only on a table whose write is a Newest-version write.
    newest = (table_write(text) or proposed_write(text)) == TableWrite.NEWEST_VERSION
    for line in code_of(text).split("\n"):
        kind = kind_of(line)
        if kind in (SEED_LIMIT, TABLE_WRITE, TABLE_VERSION) and rebuilt:
            continue
        if kind == TABLE_VERSION and not newest:
            continue
        if kind in kinds and is_open(line):
            where, quoted, proposal, set_up = "", False, "", ""
            if kind in LINE_KINDS:
                read = LINE_KINDS[kind]
                where = read.line.match(line)[read.where] or ""
            if kind == TAG:
                quoted, proposal, set_up = (_tag_is_quoted(line), tag_proposal(line),
                                            tag_set_up(line))
            if kind == KEY and PROPOSED_FROM_QUERY_AGAIN in line:
                where = KEY_FROM_QUERY
            if kind == SEED_LIMIT:
                proposal = seed_proposal(line)
            if kind == COLUMN_NAME:
                proposal = COLUMN_NAME_LINE.match(line)["name"]
            still_open.append(Decision(table, kind, _subject_of(kind, line), where, quoted,
                                       proposal, set_up))
    return still_open


def _subject_of(kind: str, line: str) -> str:
    """What a Decision's line is about: a guessed type's column, the <...> a placeholder's
    line holds first, the Key proposed on an open key= line, as Python, such as '["run_id"]',
    or, for a kind of LINE_KINDS, what its line names: a tag's NAME, the name or table
    proposed, a Pivot filter's field, or the table's kind proposed, "" where none is."""
    if kind == GUESSED_TYPE:
        return COLUMN_LINE.match(line)["column"]
    if kind in LINE_KINDS:
        read = LINE_KINDS[kind]
        subject = read.line.match(line)[read.subject]
        if subject is None:  # a KIND or WRITE line with nothing proposed
            return ""
        return ast.literal_eval(subject) if read.subject_in_quotes else subject
    if kind == PLACEHOLDER:
        return PLACEHOLDER_WORD.search(line).group()
    if kind == KEY:
        proposal = _PROPOSED_IN_COMMENT.search(line)
        return proposal["key"] if proposal else ""
    return ""


def todo_lines(text: str) -> list[tuple[int, str]]:
    """Each TODO: line of a Table reference that is no Decision, such as its docstring's
    first line or does_not_add_up=, by its number in the file, from 1, and its text, a
    docstring's without its quote marks: it waits on nothing."""
    # The lines before its code are its docstring's: a TODO there is never a Decision.
    docstring_lines = text.count("\n") - code_of(text).count("\n")
    found = []
    for number, line in enumerate(text.split("\n"), 1):
        if "TODO:" not in line:
            continue
        if number <= docstring_lines:
            found.append((number, line.strip().strip('"').strip()))
        elif not kind_of(line) and not line.strip().startswith("#"):
            found.append((number, line.strip()))
    return found


def still_to_fill_in(what: str) -> str:
    """What a report says of an answer left <FILL IN>, as check() printed it: `what`, such as
    "its answer", is still to write."""
    return (f"is still {FILL_IN}: write {what} in the decisions cell in its place, then run "
            "the step's cell that writes the answers again")


def is_left_to_fill_in(value: object) -> bool:
    """Whether an answer is <FILL IN> as check() printed it, or what is left of it, such as
    "FILL IN" with its brackets taken off: no answer."""
    return isinstance(value, str) and "fill in" in value.lower()


def is_answered(decision: Decision, answer: dict[str, object]) -> bool:
    """Whether a table's answer in the decisions cell answers this Decision: one left
    <FILL IN>, as check() prints it to paste, doesn't. A seed limit is answered too by the
    answer's kind, "rebuilt", since a Rebuilt table has no Seed; and so is a write."""
    if decision.kind in (SEED_LIMIT, TABLE_WRITE, TABLE_VERSION) and (
            answer.get(ANSWERS[TABLE_KIND]) == TableKind.REBUILT):
        return True
    if decision.kind in ANSWERED_BY_SUBJECT:
        answers = answer.get(ANSWERS[decision.kind])
        return (isinstance(answers, dict) and decision.subject in answers
                and not is_left_to_fill_in(answers[decision.subject]))
    return (decision.kind in ANSWERS and ANSWERS[decision.kind] in answer
            and not is_left_to_fill_in(answer[ANSWERS[decision.kind]]))


def table_answer(answers: dict[str, object], table: str, text: str) -> dict[str, object]:
    """One table's answer in a decisions cell, `answers`, its Table reference's text being
    `text`: what "all_tables" answers for it first, then the table's own answer over that, kind
    by kind and, for tags, tag by tag. A "key" of "proposed" is the table's proposed Key, or
    no answer when it has none."""
    own = answers.get(table)
    if not isinstance(own, dict):
        own = {}
    every = answers.get(ALL_TABLES)
    answer = {}
    if isinstance(every, dict):
        answer = all_tables_answer(every, table, text)
    for kind, value in own.items():
        if kind == ANSWERS[TAG] and isinstance(value, dict) and kind in answer:
            answer[kind] = {**answer[kind], **value}
        else:
            answer[kind] = value
    return _with_proposals_accepted(answer, text)


def _with_proposals_accepted(answer: dict[str, object], text: str) -> dict[str, object]:
    """A table's answer with each "proposed" of its "key", "kind" and "write" made the Key,
    the kind or the write its Table reference's text proposes, or left out where it proposes
    none."""
    for kind, proposal_of in ((KEY, proposed_key), (TABLE_KIND, proposed_kind),
                              (TABLE_WRITE, proposed_write), (TABLE_VERSION, proposed_version)):
        if answer.get(ANSWERS[kind]) != ACCEPT_PROPOSED:
            continue
        del answer[ANSWERS[kind]]
        proposal = proposal_of(text)
        if proposal is not None:
            answer[ANSWERS[kind]] = proposal
    return answer


def _proposal_on(text: str, pattern: re.Pattern[str]) -> str | None:
    """What the line of a Table reference matching `pattern`, its KIND or WRITE line, proposes,
    or None when it proposes nothing, or there is no such line."""
    for line in code_of(text).split("\n"):
        found = pattern.match(line)
        if found and found["proposal"]:
            return found["proposal"]
    return None


def _answer_on(text: str, pattern: re.Pattern[str]) -> str | None:
    """The answer the line of a Table reference matching `pattern`, its KIND or WRITE line,
    holds, or None while it is open, or where there is no such line."""
    for line in code_of(text).split("\n"):
        found = pattern.match(line)
        if found and not found["todo"]:
            return ast.literal_eval(found["value"])
    return None


def proposed_kind(text: str) -> TableKind | None:
    """The kind a Table reference's KIND line proposes, which an answer of "proposed" accepts,
    or None when it proposes none, or has no KIND line."""
    proposal = _proposal_on(text, KIND_LINE)
    return None if proposal is None else TableKind(proposal)


def table_kind(text: str) -> TableKind | None:
    """A Saved table's kind as its Table reference's KIND line answers it, Rebuilt or History;
    None while it is open, or where the Table reference has no KIND line, as a table made before
    8.10 has none until it is upgraded. Each place that asks a table's kind asks it here."""
    answer = _answer_on(text, KIND_LINE)
    return None if answer is None else TableKind(answer)


def proposed_write(text: str) -> TableWrite | None:
    """The write a Table reference's WRITE line proposes, which an answer of "proposed"
    accepts, or None when it proposes none, or has no WRITE line."""
    proposal = _proposal_on(text, WRITE_LINE)
    return None if proposal is None else TableWrite(proposal)


def table_write(text: str) -> TableWrite | None:
    """How a History table's write adds its rows, as its Table reference's WRITE line answers
    it (Toolbox 8.10, ticket 12); None while it is open, or where there is no WRITE line, as a
    Rebuilt table has none. Each place that asks a table's write asks it here."""
    answer = _answer_on(text, WRITE_LINE)
    return None if answer is None else TableWrite(answer)


def proposed_version(text: str) -> str | None:
    """The Version column a Table reference's VERSION line proposes, which an answer of
    "proposed" accepts, or None when it proposes none, or has no VERSION line."""
    return _proposal_on(text, VERSION_LINE)


def table_version(text: str) -> str | None:
    """The Version column of a table's Newest-version write, as its Table reference's VERSION
    line names it (Toolbox 8.11, ticket 03); None while it is open, or where there is no
    VERSION line, as only a table whose write is "newest_version" has one."""
    return _answer_on(text, VERSION_LINE)


def table_key(text: str) -> list[str] | None:
    """The Key a Table reference's key= line holds, made or proposed, or None for none, or one
    still open."""
    for line in code_of(text).split("\n"):
        written = _ANSWERED_KEY.match(line)
        if written and kind_of(line) == KEY and not is_open(line):
            key = ast.literal_eval(written["value"])
            return key if isinstance(key, list) else None
    return None


def has_write_line(text: str) -> bool:
    """Whether a Table reference holds a WRITE line, open or answered."""
    return any(WRITE_LINE.match(line) for line in code_of(text).split("\n"))


def has_kind_line(text: str) -> bool:
    """Whether a Table reference holds a KIND line, open or answered."""
    return any(KIND_LINE.match(line) for line in code_of(text).split("\n"))


def proposed_key(text: str) -> list[str] | None:
    """The Key a Table reference's key= line holds as proposed, which an answer of "proposed"
    accepts: one worked out of its query or its logic, made already, or one worked out of its
    rows, still open with the proposal in its comment; None when its Key is no proposal."""
    for line in code_of(text).split("\n"):
        if kind_of(line) != KEY:
            continue
        in_comment = _PROPOSED_IN_COMMENT.search(line)
        if in_comment:
            return ast.literal_eval(in_comment["key"])
        written = _KEY_VALUE.match(line)
        if written and (PROPOSED in line or PROPOSED_FROM_LOGIC in line):
            return ast.literal_eval(written["value"])
    return None


def all_tables_answer(every: dict[str, object], table: str, text: str) -> dict[str, object]:
    """What "all_tables", `every`, answers for one table, its Table reference's text being
    `text`: its seed limits as they are, for the seed to read; each tag of "tags" the table
    holds; its kind, for a table with a KIND line; and, for a "key" or "kind" of "proposed",
    "proposed", which table_answer turns into its proposal.
    An answer left <FILL IN> answers none; write_decisions names it once, for all_tables."""
    answer: dict[str, object] = {}
    if every.get(ANSWERS[KEY]) == ACCEPT_PROPOSED:
        answer[ANSWERS[KEY]] = ACCEPT_PROPOSED
    kind = every.get(ANSWERS[TABLE_KIND])
    if kind is not None and not is_left_to_fill_in(kind) and has_kind_line(text):
        answer[ANSWERS[TABLE_KIND]] = kind
    write = every.get(ANSWERS[TABLE_WRITE])
    if write is not None and not is_left_to_fill_in(write) and has_write_line(text):
        answer[ANSWERS[TABLE_WRITE]] = write
    if SEED in every and not is_left_to_fill_in(every[SEED]):
        answer[SEED] = every[SEED]
    tags = every.get(ANSWERS[TAG])
    if isinstance(tags, dict):
        held = tag_names(text)
        answer[ANSWERS[TAG]] = {name: value for name, value in tags.items()
                                if name in held and not is_left_to_fill_in(value)}
    return answer


def with_proposals(text: str, table: str, columns: dict[str, str],
                   key: list[str] | None) -> str:
    """A Table reference's text, as write_table_reference wrote it, with what
    project.add_references proposes written in (Toolbox 8.5): its first line, what one row is,
    from `key`, the Key it worked out of the table's rows, such as "One row per run_id.", and
    its key= line holding that Key, still open, to accept; and its does_not_add_up= from its
    columns' names and types. Each is marked proposed. With no Key, its first line and key=
    stay TODO lines."""
    lines = text.split("\n")
    for number, line in enumerate(lines):
        if key is not None and line == f'"""{table} - {ROW_TODO}"""':
            lines[number] = f'"""{table} - One row per {in_words(key)}."""{PROPOSED_ROW}'
        elif key is not None and line.startswith("    key=None,  # TODO:"):
            lines[number] = (f"    key=None,{PROPOSED_FROM_ROWS}{escaped_literal(key)}, "
                             "checked: accept it in the decisions cell")
        elif line.startswith("    does_not_add_up=[],  # TODO:"):
            lines[number] = _does_not_add_up_line(proposed_does_not_add_up(columns))
    return "\n".join(lines)


def _with_row_line_proposed_again(text: str, key: object) -> str:
    """A Table reference's text with its first line, what one row is, proposed again from the
    Key just written, `key`, while it is still the one project.add_references proposed: a TODO
    again for a Key of None. Any other first line is kept, as yours."""
    lines = text.split("\n")
    found = re.fullmatch(r'"""(?P<table>\S+) - One row per .*\."""' + re.escape(PROPOSED_ROW),
                         lines[0])
    if found is None:
        return text
    if isinstance(key, list) and key:
        lines[0] = f'"""{found["table"]} - One row per {in_words(key)}."""{PROPOSED_ROW}'
    else:
        lines[0] = f'"""{found["table"]} - {ROW_TODO}"""'
    return "\n".join(lines)


def _does_not_add_up_line(proposed: list[str]) -> str:
    """A Table reference's does_not_add_up= line holding the columns proposed, marked so."""
    if not proposed:
        return ("    does_not_add_up=[],  # proposed: no name says average, ratio, percent or "
                "rate")
    return (f"    does_not_add_up={escaped_literal(proposed)},  # proposed from its columns' "
            "names")


def proposed_does_not_add_up(columns: dict[str, str]) -> list[str]:
    """The columns, of `columns` by name and type, whose names say their values don't add up
    across rows: an average, avg_*; a ratio, a percent or a rate, *_ratio, *_pct or *_rate;
    and a double named *_per_*, such as runs_per_day."""
    proposed = []
    for column, kind in columns.items():
        name = column.lower()
        if (name.startswith("avg_") or name.endswith(("_ratio", "_pct", "_rate"))
                or ("_per_" in name and str(kind).lower() == "double")):
            proposed.append(column)
    return proposed


def location_under(root: str, table: str) -> str:
    """A table's own folder under its Database's location_root, <root>/<db>.db/<table>:
    "/data/team" gives mart_dev.weekly_ops "/data/team/mart_dev.db/weekly_ops"."""
    database, short = split_table_name(table)
    return f"{root.rstrip('/')}/{database}.db/{short}"


def answered_text(text: str, answer: dict[str, object], reference: str) -> Answered:
    """A Table reference's text, at `reference`, with each open Decision the answer answers
    written into its line, a key= line marked # proposed and a tag's line too, answered or not,
    and each answer left unwritten named: one for any other Decision made already, a type for
    a column that wasn't guessed, or a tag's answer in a form that can't stand where the tag
    stood. An answer that matches no Decision at all, project.write_decisions refuses before
    this runs."""
    answered = Answered(text)
    lines = text.split("\n")
    for number, line in enumerate(lines):
        changeable = (PROPOSED in line or PROPOSED_FROM_LOGIC in line
                      or kind_of(line) in LINE_KINDS)
        if not is_open(line) and not changeable:
            continue
        written, name = _answered_line(line, answer)
        if written is None:
            continue
        if kind_of(line) == TAG and not is_open(line) and written != line:
            answered.changed.append(f"tags: {tag_name_of(line)} is "
                                    f"{_tag_answer_shown(written)} now, in place of "
                                    f"{_tag_answer_shown(line)}")
        lines[number] = written
        answered.written.append(name)
    seeded = "\n".join(lines)
    if ANSWERS[TABLE_KIND] in answered.written:
        seeded = _with_blocks_for_its_kind(seeded)
        # A WRITE line the kind's answer just added takes the write answered beside it.
        with_write = _with_added_write_answered(seeded, answer)
        if with_write is not None and ANSWERS[TABLE_WRITE] not in answered.written:
            seeded = with_write
            answered.written.append(ANSWERS[TABLE_WRITE])
    if ANSWERS[TABLE_WRITE] in answered.written:
        seeded, added = _with_version_for_its_write(seeded, answer)
        if added:
            answered.written.append(ANSWERS[TABLE_VERSION])
    if ANSWERS[KEY] in answered.written:
        seeded = _with_row_line_proposed_again(seeded, answer[ANSWERS[KEY]])
    answered.text = _with_run_value_imports(seeded, answer)
    answered.unwritten += _unwritten(answer, answered.written, reference)
    answered.unwritten += _tags_unwritten(answer, text)
    return answered


def _unwritten(answer: dict[str, object], written: list[str], reference: str) -> list[str]:
    """A line naming each answer `answer` gives that wasn't written into `reference`, and
    why."""
    unwritten = []
    rebuilt = answer.get(ANSWERS[TABLE_KIND]) == TableKind.REBUILT
    for name in (SEED, ANSWERS[TABLE_WRITE]):
        if is_left_to_fill_in(answer.get(name)) and not rebuilt:
            unwritten.append(f"{name} {still_to_fill_in('its answer')}")
    for name in (ANSWERS[LOCATION], ANSWERS[KEY]):
        if is_left_to_fill_in(answer.get(name)):
            unwritten.append(f"{name} {still_to_fill_in('its answer')}")
        elif name in answer and name not in written:
            unwritten.append(
                f"{name}: kept as {reference} holds it, made already; to change it, edit its "
                f"{name}= line there (the decisions cell says {escaped_literal(answer[name])})")
    types = answer.get(ANSWERS[GUESSED_TYPE])
    if isinstance(types, dict):
        for column, value in types.items():
            if is_left_to_fill_in(value):
                unwritten.append(f"types: {column} {still_to_fill_in('its type')}")
            elif f"types: {column}" not in written:
                unwritten.append(f"types: {column}'s type wasn't a guess: {reference} "
                                 "gives it already; to change it, edit its line there")
    return unwritten


def _tags_unwritten(answer: dict[str, object], text: str) -> list[str]:
    """A line naming each tag answer left unwritten, and why: an answer in a form that can't
    stand where its tag stood, its line in the Table reference's text, `text`. A "tags" that
    isn't a dict, project.write_decisions refuses first."""
    tags = answer.get(ANSWERS[TAG])
    if not isinstance(tags, dict):
        return []
    tag_lines = {tag_name_of(line): line for line in text.split("\n")
                 if kind_of(line) == TAG}
    unwritten = []
    for name, value in tags.items():
        if name not in tag_lines:
            continue  # project.write_decisions refuses it first
        problem = tag_answer_problem(value, _tag_is_quoted(tag_lines[name]))
        if problem is not None:
            unwritten.append(f"tags: {name} {problem}")
    return unwritten


def _answered_line(line: str, answer: dict[str, object]) -> tuple[str | None, str]:
    """An open Decision's line written with its answer, and the answer's name, or None when
    the answer doesn't answer it."""
    kind = kind_of(line)
    for named in (LOCATION, KEY):
        name = ANSWERS[named]
        if kind == named and name in answer and not is_left_to_fill_in(answer[name]):
            return f"    {name}={escaped_literal(answer[name])},", name
    if kind in LINE_KINDS:
        return LINE_KINDS[kind].answered(line, answer.get(ANSWERS[kind]))
    types = answer.get(ANSWERS[GUESSED_TYPE])
    if kind != GUESSED_TYPE or not isinstance(types, dict):
        return None, ""
    column = _subject_of(kind, line)
    if column not in types or is_left_to_fill_in(types[column]):
        return None, ""
    written = f"        {escaped_literal(column)}: {escaped_literal(types[column])},"
    return written, f"types: {column}"


def _answered_column_name(line: str, names: object) -> tuple[str | None, str]:
    """A COLUMN_NAMES line written with its answer, its TODO taken off, and the answer's name:
    the name proposed kept for "proposed", or the name given; None for no answer."""
    found = COLUMN_NAME_LINE.match(line)
    key = found["key"]
    if not isinstance(names, dict) or key not in names:
        return None, ""
    name = names[key]
    if not isinstance(name, str) or is_left_to_fill_in(name):
        return None, ""
    if name == ACCEPT_PROPOSED:
        name = found["name"]
    return f'    "{key}": "{name}",  # for {found["what"]}', f"columns: {key}"


def _answered_tag(line: str, tags: object) -> tuple[str | None, str]:
    """A tag's line written with its answer, its comment kept, and the answer's name, or None
    when `tags` gives it none, or one in a form that can't stand where the tag stood."""
    name = tag_name_of(line)
    if not isinstance(tags, dict) or name not in tags:
        return None, ""
    value = tags[name]
    if tag_answer_problem(value, _tag_is_quoted(line)) is not None:
        return None, ""
    found = TAG_LINE.match(line)
    if callable(value):
        written = value.__qualname__
    elif _is_hivevar(value):
        written = repr(value)
    else:
        written = escaped_literal(value)
    return f"    {found['name']}: {written},  {found['comment']}", f"tags: {name}"


def _answered_name(line: str, name: object) -> tuple[str | None, str]:
    """A NAME line written with its answer, its TODO taken off, and the answer's name: the
    name proposed kept for "proposed", or the name given; None for no answer."""
    if not isinstance(name, str) or is_left_to_fill_in(name):
        return None, ""
    found = NAME_LINE.match(line)
    if name == ACCEPT_PROPOSED:
        name = found["name"]
    return f'NAME = "{name}"  # {found["what"]}', ANSWERS[NAME]


def _answered_source(line: str, sources: object) -> tuple[str | None, str]:
    """A SOURCES line written with its answer, its TODO taken off, and the answer's name: the
    table proposed kept for "proposed", or the table given; None for no answer."""
    found = SOURCE_LINE.match(line)
    proposed = found["proposed"]
    if not isinstance(sources, dict) or proposed not in sources:
        return None, ""
    table = sources[proposed]
    if not isinstance(table, str) or is_left_to_fill_in(table):
        return None, ""
    if table == ACCEPT_PROPOSED:
        table = found["table"]
    return (f'    "{proposed}": "{table}",  # the database table {found["what"]} samples',
            f"sources: {proposed}")


def _answered_pivot_filter(line: str, filters: object) -> tuple[str | None, str]:
    """A PIVOT_FILTERS line written with its answer, its TODO taken off, and the answer's
    name: "keep" for "proposed"; None for no answer, or one that is none of the four, which
    project.write_decisions refuses first."""
    found = PIVOT_FILTER_LINE.match(line)
    field = ast.literal_eval(found["field"])
    if not isinstance(filters, dict) or field not in filters:
        return None, ""
    answer = filters[field]
    if answer == ACCEPT_PROPOSED:
        answer = PivotFilterAnswer.KEEP
    if answer not in tuple(PivotFilterAnswer):
        return None, ""
    return (f'    {found["field"]}: "{answer}",  # {found["what"]}',
            f"{ANSWERS[PIVOT_FILTER]}: {field}")


def _answered_kind(line: str, kind: object) -> tuple[str | None, str]:
    """A KIND line written with its answer, "rebuilt" or "history", marked answered in place of
    its TODO and what was proposed kept, and the answer's name; None for no answer, or one
    that is neither, which project.write_decisions refuses first. table_answer has turned
    "proposed" into the kind proposed already."""
    if kind not in tuple(TableKind):
        return None, ""
    found = KIND_LINE.match(line)
    return f'KIND = "{kind}"  # {_answered_comment(kind, found)}', ANSWERS[TABLE_KIND]


def kind_block(proposal: TableKind | None, why: str, *, answered: bool = False) -> list[str]:
    """The lines of a table's kind, as convert and new_table write it into its Table reference:
    the kind proposed from its write and why, or, with none, why nothing is, an open Decision
    either way. With `answered`, as project.upgrade() writes it for a table written before
    8.10, a kind proposed is written in as answered; one with none stays open."""
    if proposal is None:
        return [*KIND_COMMENT, f"KIND = None  # TODO: {NOTHING_PROPOSED}: {why}"]
    if answered:
        return [*KIND_COMMENT,
                f'KIND = "{proposal}"  # {ANSWERED_KIND}{ACCEPTING}proposed {proposal}: {why}']
    return [*KIND_COMMENT, f'KIND = "{proposal}"  # TODO: proposed {proposal}: {why}']


def pivot_filter_answers(text: str) -> dict[str, str]:
    """Each Pivot filter's answer a Table reference's PIVOT_FILTERS gives, by its field: one
    still open is kept, "keep", as converted."""
    found = {}
    for line in code_of(text).split("\n"):
        pivot_filter = PIVOT_FILTER_LINE.match(line)
        if pivot_filter:
            found[ast.literal_eval(pivot_filter["field"])] = pivot_filter["answer"]
    return found


def pivot_filters_block(filters: dict[str, str]) -> list[str]:
    """The lines of PIVOT_FILTERS, as a Conversion writes it into a Table reference: each
    Pivot filter by its field, `filters` giving what it keeps in words, kept as converted,
    each an open Decision."""
    lines = [*PIVOT_FILTERS_COMMENT, PIVOT_FILTERS_START]
    lines += [f'    {escaped_literal(field)}: "{PivotFilterAnswer.KEEP}",  # TODO: proposed: '
              f"{what}"
              for field, what in filters.items()]
    return [*lines, "}"]


@dataclass(frozen=True)
class LogicColumns:
    """What a table's logic gives once a Pivot filter's answer rewrote it (Toolbox 8.9): its
    columns and types, "" for each nothing told; its partition columns; the Key proposed from
    its query, or None; the columns its answers added to what one row is; and its TAGS lines,
    as converting.tags_block writes them."""

    columns: dict[str, str]
    partitions: list[str]
    key: list[str] | None
    grain_added: list[str]
    tags: list[str]


def with_logic_columns(text: str, given: LogicColumns) -> str:
    """A Table reference's text with the columns, partition columns, Key and Script tags its
    logic gives, `given`: each column's line kept where it had one, a new one typed as it is
    given, "string" marked a guess where that is "", and one the logic no longer gives taken
    out; partitioned_by= for its partition columns, or none; its key= as key_line_kept says;
    and TAGS holding each tag given, each kept as answered where it was, with no TAGS once
    there is none."""
    lines = text.split("\n")
    start = lines.index("    columns={")
    end = lines.index("    },", start)
    had = {COLUMN_LINE.match(line)["column"]: line for line in lines[start + 1:end]}
    lines[start + 1:end] = [had.get(column) or _column_line(column, kind)
                            for column, kind in given.columns.items()]
    lines = [line for line in lines if not line.startswith("    partitioned_by=")]
    if given.partitions:
        lines.insert(lines.index("    },", start) + 1,
                     f"    partitioned_by={escaped_literal(given.partitions)},")
    key: object = given.key
    for number, line in enumerate(lines):
        if line.startswith("    key="):
            lines[number], key = key_line_kept(line, given)
    rewritten = _with_tags_block("\n".join(lines), given.tags)
    return _with_run_value_imports(_with_row_line_proposed_again(rewritten, key), {})


def key_line_kept(line: str, given: LogicColumns) -> tuple[str, object]:
    """A table's key= line once a Pivot filter's answer rewrote its logic, and the Key it
    holds: a Key you answered is kept while its columns still fit, every column a column of
    the table and holding each column the answers added to what one row is; where they no
    longer fit, the Key proposed from its query, open, to accept. A Key the Toolbox proposed,
    or one still open, is the one proposed from its query now, made, as convert writes it."""
    answered = _ANSWERED_KEY.match(line)
    if (answered is None or is_open(line) or PROPOSED in line
            or PROPOSED_FROM_LOGIC in line):
        return _proposed_key_line(given.key, next(iter(given.columns))), given.key
    try:
        kept = ast.literal_eval(answered["value"])
    except (ValueError, SyntaxError):  # a Key written by hand that isn't plain: kept
        return line, None
    if not isinstance(kept, list):
        return line, kept
    fits = all(column in given.columns for column in kept) and all(
        column in kept for column in given.grain_added)
    if fits or given.key is None:
        return line, kept
    return (f"    key=None,{PROPOSED_FROM_ROWS}{escaped_literal(given.key)}"
            f"{PROPOSED_FROM_QUERY_AGAIN}", None)


def _column_line(column: str, kind: str) -> str:
    """A column's line in a Table reference's columns={...}: "string", marked a guess, where
    nothing told its type."""
    if not kind:
        return f"        {escaped_literal(column)}: \"string\",{GUESSED}"
    return f"        {escaped_literal(column)}: {escaped_literal(kind)},"


def _proposed_key_line(key: list[str] | None, first: str) -> str:
    """A key= line holding the Key proposed from a table's query, or a Decision to make where
    none was."""
    if key is None:
        return ("    key=None,  # TODO: the columns that pick out one row, such as "
                f'key=["{first}"]')
    return f"    key={escaped_literal(key)},{PROPOSED}"


def _with_tags_block(text: str, tags: list[str]) -> str:
    """A Table reference's text with TAGS holding each tag line of `tags`, one answered
    already kept as it is; with none, no TAGS. A new TAGS goes above PIVOT_FILTERS and the
    comment over it."""
    lines = text.split("\n")
    new = {tag_name_of(line): line for line in tags if TAG_LINE.match(line)}
    if TAGS_START not in lines:
        if not new:
            return text
        at = lines.index(PIVOT_FILTERS_START)
        while at > 0 and lines[at - 1].startswith("#"):
            at -= 1
        return "\n".join([*lines[:at], *tags, "", *lines[at:]])
    start = lines.index(TAGS_START)
    end = lines.index("}", start)
    had = {tag_name_of(line): line for line in lines[start + 1:end] if TAG_LINE.match(line)}
    if new:
        lines[start + 1:end] = [had.get(name, line) for name, line in new.items()]
        return "\n".join(lines)
    above = start
    while above > 0 and lines[above - 1].startswith("#"):
        above -= 1
    del lines[above:end + 2]  # the comment above, TAGS and the blank line after it
    return "\n".join(lines)


def name_answered(text: str) -> str | None:
    """The name a Table reference's NAME line gives its table, or None where it has none."""
    for line in code_of(text).split("\n"):
        found = NAME_LINE.match(line)
        if found:
            return found["name"]
    return None


def sources_answered(text: str) -> dict[str, str]:
    """Each database table a Table reference's SOURCES gives, by the one it was proposed as."""
    found = {}
    for line in code_of(text).split("\n"):
        source = SOURCE_LINE.match(line)
        if source:
            found[source["proposed"]] = source["table"]
    return found


def column_names_block(columns: dict[str, tuple[str, str]]) -> list[str]:
    """The lines of COLUMN_NAMES, as a Conversion writes it into a Table reference: each
    column its Hive gives no name, by its key, with the name proposed for it and its
    expression, `columns` giving both by the key, each an open Decision."""
    lines = [*COLUMN_NAMES_COMMENT, COLUMN_NAMES_START]
    for key, (name, expression) in columns.items():
        lines.append(f'    "{key}": "{name}",  # TODO: proposed for {expression}')
    return [*lines, "}"]


def column_names_answered(text: str) -> dict[str, str]:
    """Each name a Table reference's COLUMN_NAMES gives, answered or proposed, by its
    column's key; none where it has none."""
    found = {}
    for line in code_of(text).split("\n"):
        named = COLUMN_NAME_LINE.match(line)
        if named:
            found[named["key"]] = named["name"]
    return found


def with_columns_renamed(text: str, renamed: dict[str, str]) -> str:
    """A Table reference's text with each column `renamed` names again, old name by new, such
    as {"_c1": "runs"}, named so where a Table reference names a column (Toolbox 8.12, ticket
    02): written in quotes, as columns={...}, partitioned_by, key and descriptions write it,
    and read off the table, as busy_jobs._c1 in its Aliases' examples. Each old name is one
    Hive gives a column with no name, _c and its place, which no other word of it is."""
    for old, new in renamed.items():
        text = re.sub(rf'"{re.escape(old)}"', f'"{new}"', text)
        text = re.sub(rf"(?<=\w\.){re.escape(old)}\b", new, text)
    return text


def without_column_names(text: str) -> str:
    """A Table reference's text with no COLUMN_NAMES: the comment over it, it and the blank
    line after it taken out, as project.write_decisions does once each is answered."""
    lines = text.split("\n")
    if COLUMN_NAMES_START not in lines:
        return text
    start = lines.index(COLUMN_NAMES_START)
    end = lines.index("}", start)
    above = start
    while above > 0 and lines[above - 1].startswith("#"):
        above -= 1
    del lines[above:end + 2]
    return "\n".join(lines)


def name_block(table: str, final: str, workbook: str) -> list[str]:
    """The lines of a NAME Decision, as a Conversion writes it into a Table reference: the
    name `table`, proposed for the final `final` of `workbook`."""
    return [*NAME_COMMENT, f'NAME = "{table}"  # TODO: proposed for {final} of {workbook}']


def sources_block(sources: dict[str, str]) -> list[str]:
    """The lines of SOURCES, as a Conversion writes it into a Table reference: each database
    table proposed, by the range it is proposed for, each an open Decision."""
    lines = [*SOURCES_COMMENT, SOURCES_START]
    lines += [f'    "{table}": "{table}",  # TODO: proposed: the database table {where} samples'
              for table, where in sources.items()]
    return [*lines, "}"]


def paste_lines(still_open: list[Decision], proposed: list[str] | None = None) -> list[str]:
    """The lines of a whole DECISIONS = {...} to paste into a decisions cell: each Decision of
    `still_open` the cell answers, by its table, each value still to give <FILL IN>, a guessed
    type's proposal "string", an open Key's proposal, and a comment beside each saying what to
    write. A tag more than one table holds is offered once, under "all_tables", by its NAME,
    where it stands bare in each or inside quotes in each. When `proposed`, the tables whose
    Key the Toolbox proposed, names two or more, "all_tables" offers "key": "proposed", which
    accepts each, in place of each table's own."""
    accepts_every_key = len(set(proposed or [])) > 1
    answered = [decision for decision in still_open if decision.kind in ANSWERS
                and not (accepts_every_key and decision.kind == KEY and decision.subject)]
    shared = _shared_decisions(answered)
    shared_kinds = [_shared_kind(decision) for decision in shared]
    by_table: dict[str, list[Decision]] = {}
    for decision in answered:
        if _shared_kind(decision) not in shared_kinds:
            by_table.setdefault(decision.table, []).append(decision)
    lines = [*_proposals_set_up(answered), f"{DECISIONS_NAME} = {{",
             *_all_tables_lines(shared, accepts_every_key)]
    for table, decided in by_table.items():
        lines.append(f"    {escaped_literal(table)}: {{")
        kinds = {decision.kind for decision in decided}
        database, short = table.split(".", 1)
        if LOCATION in kinds:
            lines.append(f'        "location": "{FILL_IN}",  # its folder, such as '
                         f'"/data/your_team/{database}.db/{short}"')
        lines += _key_lines([each for each in decided if each.kind == KEY])
        lines += _types_lines([each for each in decided if each.kind == GUESSED_TYPE])
        lines += _column_names_lines([each for each in decided if each.kind == COLUMN_NAME])
        lines += _tags_lines([each for each in decided if each.kind == TAG])
        lines += _name_lines([each for each in decided if each.kind == NAME])
        lines += _sources_lines([each for each in decided if each.kind == SOURCE])
        lines += _pivot_filters_lines([each for each in decided if each.kind == PIVOT_FILTER])
        lines += _kind_lines([each for each in decided if each.kind == TABLE_KIND])
        lines += _write_answer_lines([each for each in decided if each.kind == TABLE_WRITE])
        lines += _version_lines([each for each in decided if each.kind == TABLE_VERSION])
        lines += _seed_lines([each for each in decided if each.kind == SEED_LIMIT])
        lines.append("    },")
    return [*lines, "}"]


def _shared_kind(decision: Decision) -> tuple[str, str, bool] | None:
    """What a Decision answered for several tables at once has in common: a tag's NAME and
    whether it stands inside quotes, or a kind with nothing proposed; None for a location, a
    Key, a type or a kind proposed, which each table answers itself."""
    if decision.kind == TAG:
        return (TAG, decision.subject, decision.quoted)
    if decision.kind in (TABLE_KIND, TABLE_WRITE) and not decision.subject:
        return (decision.kind, "", False)
    if decision.kind == SEED_LIMIT and not decision.proposal:
        return (SEED_LIMIT, "", False)
    return None


def _shared_decisions(still_open: list[Decision]) -> list[Decision]:
    """The first of each Decision of `still_open` that more than one table holds, which
    paste_lines offers under "all_tables"."""
    tables_of: dict[tuple[str, str, bool], list[Decision]] = {}
    for decision in still_open:
        kind = _shared_kind(decision)
        if kind is not None:
            tables_of.setdefault(kind, []).append(decision)
    shared = []
    for found in tables_of.values():
        tables = {decision.table for decision in found}
        if len(tables) > 1:
            shared.append(found[0])
    return shared


def _all_tables_lines(shared: list[Decision], accepts_every_key: bool) -> list[str]:
    """The lines of "all_tables" in DECISIONS to paste: "key": "proposed" when it
    `accepts_every_key`, each shared tag's <FILL IN>, with how its answer is written, and the
    kind's, where nothing is proposed for several tables."""
    if not shared and not accepts_every_key:
        return []
    lines = [f'    "{ALL_TABLES}": {{  # answers for every table of this notebook; a table\'s '
             "own answer, under its name, overrides it"]
    if accepts_every_key:
        lines.append(f'        "{ANSWERS[KEY]}": "{ACCEPT_PROPOSED}",  # accepts each table\'s '
                     "proposed Key, marked # proposed in its Table reference, as if typed")
    # Where a shared tag stands differs from table to table, so its hint names no place.
    lines += _tags_lines([replace(decision, where="") for decision in shared
                          if decision.kind == TAG])
    if any(decision.kind == TABLE_KIND for decision in shared):
        lines.append(f'        "{ANSWERS[TABLE_KIND]}": "{FILL_IN}",  # "{TableKind.REBUILT}" '
                     f'or "{TableKind.HISTORY}", for each table nothing was proposed for, as '
                     "check() says why")
    if any(decision.kind == TABLE_WRITE for decision in shared):
        lines.append(f'        "{ANSWERS[TABLE_WRITE]}": "{FILL_IN}",  '
                     f"# {SHARED_WRITES_IN_WORDS}, for each History table nothing was proposed "
                     "for, as check() says why")
    if any(decision.kind == SEED_LIMIT for decision in shared):
        lines.append(f'        "{SEED}": "{FILL_IN}",  # the past rows each History table\'s '
                     'Seed loads, nothing proposed, as check() says why: by partition column, '
                     'such as {"dt": {"from": "2026-09-01"}}, or {} for every Partition')
    return [*lines, "    },"]


def _key_lines(keys: list[Decision]) -> list[str]:
    """The line of one table's "key" in DECISIONS to paste, for its open Key: its proposal,
    when the Toolbox proposed one, else <FILL IN>."""
    if not keys:
        return []
    if keys[0].subject and keys[0].where == KEY_FROM_QUERY:
        return [f'        "{ANSWERS[KEY]}": {keys[0].subject},  # proposed from its query, as '
                "its Pivot filters' answers changed what one row is: keep it to accept it, or "
                "write another, or None"]
    if keys[0].subject:
        return [f'        "{ANSWERS[KEY]}": {keys[0].subject},  # proposed, and check_key '
                "found it holds: keep it to accept it, or write another, or None"]
    return [f'        "{ANSWERS[KEY]}": "{FILL_IN}",  # a list, such as ["job_id", "dt"], or '
            "None when no columns name one row"]


def _column_names_lines(columns: list[Decision]) -> list[str]:
    """The lines of one table's "columns" in DECISIONS to paste: each column its Hive gives
    no name, by its key, with the name proposed for it."""
    if not columns:
        return []
    lines = [f'        "{ANSWERS[COLUMN_NAME]}": {{']
    for decision in columns:
        lines.append(f"            {escaped_literal(decision.subject)}: "
                     f"{escaped_literal(decision.proposal)},  # proposed for {decision.where}, "
                     "which has no name but the one Hive gives it: keep it, or write a name "
                     "of your own")
    return [*lines, "        },"]


def _name_lines(names: list[Decision]) -> list[str]:
    """The line of one table's "name" in DECISIONS to paste, for its name proposed: "proposed",
    which keeps it."""
    if not names:
        return []
    return [f'        "{ANSWERS[NAME]}": "{ACCEPT_PROPOSED}",  # keeps {names[0].subject}; or '
            'a name of your own, such as "runs_by_job", renames the table']


def _sources_lines(sources: list[Decision]) -> list[str]:
    """The lines of one table's "sources" in DECISIONS to paste: each database table proposed
    for a range, "proposed", which keeps it."""
    if not sources:
        return []
    lines = [f'        "{ANSWERS[SOURCE]}": {{']
    for decision in sources:
        lines.append(f"            {escaped_literal(decision.subject)}: \"{ACCEPT_PROPOSED}\","
                     f"  # the table {decision.where} samples, such as \"ops.job_runs\"")
    return [*lines, "        },"]


def _pivot_filters_lines(pivot_filters: list[Decision]) -> list[str]:
    """The lines of one table's "pivot_filters" in DECISIONS to paste: each Pivot filter
    "keep", which keeps it as converted, with what it keeps and its other answers."""
    if not pivot_filters:
        return []
    lines = [f'        "{ANSWERS[PIVOT_FILTER]}": {{']
    for decision in pivot_filters:
        lines.append(f'            {escaped_literal(decision.subject)}: '
                     f'"{PivotFilterAnswer.KEEP}",  # {_sentence(decision.where)}. Or '
                     f'answer "{PivotFilterAnswer.FOLD}", "{PivotFilterAnswer.BATCH}" or '
                     f'"{PivotFilterAnswer.TABLES}", as its checklist says.')
    return [*lines, "        },"]


def _kind_lines(kinds: list[Decision]) -> list[str]:
    """The line of one table's "kind" in DECISIONS to paste: the kind proposed, which keeps it
    to accept it, saying why; or, with none proposed, <FILL IN>, saying why."""
    if not kinds:
        return []
    decision = kinds[0]
    if decision.subject:
        return [f'        "{ANSWERS[TABLE_KIND]}": "{decision.subject}",  # proposed, as '
                f"{decision.where}: keep it to accept it, or answer "
                f'"{_other_kind(decision.subject)}"']
    return [f'        "{ANSWERS[TABLE_KIND]}": "{FILL_IN}",  # "{TableKind.REBUILT}" or '
            f'"{TableKind.HISTORY}": nothing proposed, as {decision.where}']


# Each write a History table may have, as DECISIONS' comments name them.
WRITES_IN_WORDS = (f'"{TableWrite.APPEND}", "{TableWrite.REPLACE_PARTITION}", '
                   f'"{TableWrite.NEW_ROWS}" or "{TableWrite.NEWEST_VERSION}"')
# Each one "all_tables" may answer: not the Newest-version write, whose Version column is
# each table's own (Toolbox 8.11, ticket 03).
SHARED_WRITES_IN_WORDS = (f'"{TableWrite.APPEND}", "{TableWrite.REPLACE_PARTITION}" or '
                          f'"{TableWrite.NEW_ROWS}"')


def _version_lines(versions: list[Decision]) -> list[str]:
    """The line of one table's "version" in DECISIONS to paste, for a Newest-version write's
    Version column with nothing proposed (Toolbox 8.11, ticket 03): <FILL IN>, saying why."""
    if not versions:
        return []
    return [f'        "{ANSWERS[TABLE_VERSION]}": "{FILL_IN}",  # the column whose highest '
            f"value marks a row's newest version: nothing proposed, as {versions[0].where}"]


def _write_answer_lines(writes: list[Decision]) -> list[str]:
    """The line of one table's "write" in DECISIONS to paste, for its write with nothing
    proposed, the one kind of write left open: <FILL IN>, saying why."""
    if not writes:
        return []
    return [f'        "{ANSWERS[TABLE_WRITE]}": "{FILL_IN}",  # {WRITES_IN_WORDS}: '
            f"nothing proposed, as {writes[0].where}"]


def _seed_lines(seeds: list[Decision]) -> list[str]:
    """The line of one table's "seed" in DECISIONS to paste, for its open seed limit: its
    proposal, where project.upgrade() proposed one, to keep or change; else <FILL IN>, saying
    why nothing was proposed and how an answer is written."""
    if not seeds:
        return []
    if seeds[0].proposal:
        return [f'        "{SEED}": {seeds[0].proposal},  # proposed, as {seeds[0].where}: '
                'keep it to accept it, or write another, such as {"dt": {"from": '
                '"2026-09-01"}}']
    return [f'        "{SEED}": "{FILL_IN}",  # nothing proposed, as {seeds[0].where}: by '
            'partition column, such as {"dt": {"from": "2026-09-01"}}, or {} for every '
            'Partition; none for a "rebuilt" kind']


def _other_kind(kind: str) -> str:
    """The kind that isn't `kind`: "history" for "rebuilt", and "rebuilt" for "history"."""
    if kind == TableKind.REBUILT:
        return TableKind.HISTORY
    return TableKind.REBUILT


def _types_lines(guessed: list[Decision]) -> list[str]:
    """The lines of one table's "types" in DECISIONS to paste: each guessed type's proposal,
    "string"."""
    if not guessed:
        return []
    lines = [f'        "{ANSWERS[GUESSED_TYPE]}": {{']
    for decision in guessed:
        lines.append(f"            {escaped_literal(decision.subject)}: \"string\",  # "
                     'guessed: its type, if not string, such as "bigint"')
    return [*lines, "        },"]


def _tags_lines(tags: list[Decision]) -> list[str]:
    """The lines of one table's "tags" in DECISIONS to paste: each tag's <FILL IN>, with how
    its answer is written."""
    if not tags:
        return []
    lines = [f'        "{ANSWERS[TAG]}": {{']
    for decision in tags:
        hint = tag_hint(decision.quoted, decision.where)
        if decision.proposal:
            lines.append(f"            {escaped_literal(decision.subject)}: "
                         f"{decision.proposal},  # proposed: keep it to accept it, or "
                         f"answer another, {hint}")
        else:
            lines.append(f'            {escaped_literal(decision.subject)}: "{FILL_IN}",  '
                         f"# {hint}")
    return [*lines, "        },"]


# --- The kinds of Decision a line of their own names -----------------------------------------


@dataclass(frozen=True)
class LineKind:
    """How one kind of Decision is read from the line that holds it, and answered: the
    line's pattern; the group naming what it is about, a Python string where
    `subject_in_quotes`; the group saying where it is, or what it is; and the function that
    writes an answer into the line, giving the line written and the answer's name, or None."""

    line: re.Pattern[str]
    subject: str
    subject_in_quotes: bool
    where: str
    answered: Callable[[str, object], tuple[str | None, str]]


# Each kind of Decision whose line names what it is about: a Script tag, a name proposed for
# a workbook's final, the database table a range samples, a Pivot filter, and a table's kind.
# Each place that reads one reads it here.
LINE_KINDS = {
    COLUMN_NAME: LineKind(COLUMN_NAME_LINE, "key", False, "what", _answered_column_name),
    TAG: LineKind(TAG_LINE, "name", True, "where", _answered_tag),
    NAME: LineKind(NAME_LINE, "name", False, "what", _answered_name),
    SOURCE: LineKind(SOURCE_LINE, "proposed", False, "what", _answered_source),
    PIVOT_FILTER: LineKind(PIVOT_FILTER_LINE, "field", True, "what", _answered_pivot_filter),
    TABLE_KIND: LineKind(KIND_LINE, "proposal", False, "why", _answered_kind),
    TABLE_WRITE: LineKind(WRITE_LINE, "proposal", False, "why", _answered_write),
    TABLE_VERSION: LineKind(VERSION_LINE, "proposal", False, "why", _answered_version),
    SEED_LIMIT: LineKind(SEED_LINE, "value", False, "why", _answered_seed),
}
# The kinds whose answer in the decisions cell is a dict, one answer by what each is about.
ANSWERED_BY_SUBJECT = (GUESSED_TYPE, COLUMN_NAME, TAG, SOURCE, PIVOT_FILTER)
