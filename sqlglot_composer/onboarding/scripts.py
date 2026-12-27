"""What a Conversion reads and plans: the scripts it is given, their Hive, each staging table
folded or kept, and each table's columns and proposed Keys.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pandas as pd

from . import converting, script_events
from ..core import describe, keys
from ..core.clauses import Statement
from ..core.refusals import refuse
from ..sql_builder.core.shared import in_words, python_literal
from ..decision_types import TableWrite
from ..project_files import working_folder
from ..unchecked import UncheckedStatement


def scripts_in(folder: Path) -> list[Path]:
    """Each .hql file in a folder, in name order: what convert's FILES, left [], reads beside
    the notebook."""
    return sorted(path for path in folder.glob("*.hql") if path.is_file())


def scripts_given(call: str, files: str | list[str]) -> list[tuple[str, str]]:
    """Each script `files` names, a path or a list of them from the folder you're working
    in, as (its file's name, its Hive); refused when one isn't there."""
    if isinstance(files, str):
        files = [files]
    scripts = []
    for file in files:
        path = working_folder() / Path(file)
        if not path.is_file():
            _refuse_no_file(call, path)
        if path.name in dict(scripts):
            refuse(
                what=f"{call}: two of its files are named {path.name}.",
                why="When you give several scripts, convert uses each file's name for its last "
                "standalone SELECT.",
                fix="Rename one of the two files, then run it again.",
                error=ValueError,
            )
        # utf-8-sig: some Windows editors start a file with a byte-order mark.
        scripts.append((path.name, path.read_text(encoding="utf-8-sig")))
    return scripts


def _refuse_no_file(call: str, path: Path) -> NoReturn:
    """Refuse a file files= names that isn't there."""
    refuse(
        what=f"{call}: there is no file {path}.",
        why="convert reads each path in files= from the folder you're working in, or from "
        "the Project's top.",
        fix='Check each path, such as files=["daily.hql", "weekly.hql"].',
        error=FileNotFoundError,
    )


# The most opt-outs a Conversion adds before it stops and says which refusal it couldn't meet.
MOST_OPT_OUTS = 30


def scripts_beside_the_notebook(call: str) -> list[str]:
    """The name of each .hql file in the folder you're working in, the notebook's, in name
    order: what FILES left [] reads; refused when there is none."""
    folder = working_folder()
    found = [path.name for path in scripts_in(folder)]
    if not found:
        refuse(what=f"{call} found no .hql files in {folder}.",
               why="files=[] reads all the .hql files in the folder you're working in.",
               fix='Save the scripts there or give a path, such as files=["jobs.hql"].',
               error=FileNotFoundError)
    return found


def fold_staging_tables(call: str, statements: list[converting.BatchStatement],
                        staging: dict[str, str], database: str
                        ) -> tuple[dict[str, str], list[str], list[str]]:
    """Each staging table of a batch, with convert's choice for it, those folded and those
    that couldn't be; then each write that keeps the newest row of each Key made a
    Newest-version write. A staging table a state-based script fills again for the next run,
    which such a write's new rows read, is proposed folded too, once the views it read through
    are (Toolbox 8.11, ticket 03)."""
    staging_found = converting.staging_tables(statements)
    choices = _staging_choices(call, staging_found, staging, database)
    folded, unfoldable = converting.fold_staging(statements, choices, database)
    for table in converting.refilled_for_newest_version(statements, staging_found, database):
        staging_found[table] = converting.FOLD
        folded_now, kept_now = converting.fold_staging(statements, choices, database,
                                                       {table: converting.FOLD})
        folded, unfoldable = [*folded, *folded_now], [*unfoldable, *kept_now]
    converting.make_newest_version_writes(statements, database)
    return staging_found, folded, unfoldable


def _staging_choices(call: str, found: dict[str, str], staging: dict[str, str],
                     database: str) -> dict[str, str]:
    """The choice `staging` makes for each staging table `found`, by its name as db.table,
    refusing a choice but "fold" or "keep", or a name that isn't one."""
    if not isinstance(staging, dict):
        fix = "This Hive has no Staging tables. Leave out staging=."
        if found:
            example = python_literal(list(found)[0])
            fix = (f'Give a dict, such as staging={{{example}: "fold"}}, each table named with '
                   "its database, as convert names it.")
        refuse(what=f"{call} was given staging={python_literal(staging)}.",
               why="staging= says of each staging table, by its name, whether it is folded or "
               "kept, so it is a dict.",
               fix=fix, error=TypeError)
    choices = {}
    for name, choice in staging.items():
        given = f"staging={{{python_literal(name)}: {python_literal(choice)}}}"
        if choice not in (converting.FOLD, converting.KEEP):
            refuse(what=f"{call} was given {given}.",
                   why='Each staging table is folded or kept: "fold" or "keep", in small '
                   "letters.",
                   fix=f'Give {python_literal(name)}: "fold" or "keep".', error=ValueError)
        bare = name.replace("`", "").lower()
        table = bare if "." in bare else f"{database}.{bare}"
        if table not in found:
            fix = "Leave out staging= because this Hive has no Staging tables."
            if found:
                fix = f"Give staging= for {in_words(list(found), 'or')}."
            refuse(what=f"{call} can't use {given}.",
                   why=f"{table} isn't a Staging table that a later statement reads.",
                   fix=fix, error=ValueError)
        choices[table] = choice
    return choices


def conversion_plan(call: str, statements: list[converting.BatchStatement], dev: str,
                    rename: dict[str, str]
                    ) -> tuple[dict[str, str], list[converting.BatchStatement]]:
    """Each table the batch creates or writes and its name in dev, and its statements in the
    order they run; refused, before anything is written, when a rename= names a table the
    scripts don't create or write, or two tables share a name in dev or read each other."""
    written = {each.table for each in statements if each.kind in converting.MAKES}
    unknown = sorted(set(rename) - written)
    try:
        if unknown:
            raise converting.ConversionRefused(
                f"rename= names {in_words(unknown)}, which the scripts don't create or write: "
                "name each as its database and table, such as ops_reports.weekly_events")
        return (converting.dev_names(statements, dev, rename),
                script_events.in_batch_order(statements))
    except converting.ConversionRefused as why:
        refuse(what=f"{call} couldn't name the Saved tables or order their writes.",
               why=f"{why}.",
               fix="Check the names in rename= against the Hive. If two tables read each "
               "other, change the queries so one can run first.", error=ValueError)


def described_table(table: str, query: Callable[[str], pd.DataFrame]
                    ) -> describe.Description | None:
    """What DESCRIBE gives of a table, through your query; None when it fails, as it does for a
    table that isn't there."""
    try:
        return describe.describe_table(table, query, f"DESCRIBE {table}")
    # The original may not be there to DESCRIBE: its columns are then left to the caller.
    except Exception:  # noqa: BLE001
        return None


def described_columns(table: str, query: Callable[[str], pd.DataFrame]) -> dict[str, str]:
    """The columns and types DESCRIBE gives of a table, through your query; none when it
    fails."""
    found = described_table(table, query)
    return {} if found is None else found.columns


def target_columns(columns: dict[str, str], partitions: list[str],
                   first: converting.BatchStatement, *, one_partition: bool
                   ) -> list[str] | None:
    """The columns a batch table's write fills, in order, each partition column last, as Hive
    fills them by place: what names its query's columns with no name (ticket 02). None where
    they are its query's own, as one of them is named as Hive names a column with no name."""
    names = [*columns, *[column for column in partitions if column not in columns]]
    if any(converting.UNNAMED_NAME.fullmatch(name) for name in names):
        return None
    # INSERTs of one Partition give its value outside their SELECTs; others stacked, inside.
    fixed = converting.static_partition(first) if one_partition else {}
    return [name for name in names if name not in fixed]


def proposed_keys(built: Statement | UncheckedStatement | None,
                  partitions: list[str]) -> tuple[list[str], ...]:
    """Each Key keys.py works out of a converted query, with each of the table's partition
    columns: a write into one Partition, PARTITION (dt='...'), holds dt to one value, which
    keys.py leaves out, but the table keeps every Partition's rows. None when it finds none, or
    the query stays Hive."""
    if not isinstance(built, Statement):
        return ()
    proposed = []
    for found in keys.statement_keys(built).found:
        if found.names:
            added = [column for column in partitions if column not in found.names]
            proposed.append([*found.names, *added])
    return tuple(proposed)


def proposed_keys_of_write(built: Statement | UncheckedStatement | None, partitions: list[str],
                           columns: list[str],
                           write: TableWrite | None,
                           newest: converting.NewestVersion | None = None
                           ) -> tuple[list[str], ...]:
    """Each Key proposed for a converted table: those proposed_keys works out of its query,
    or, where its write is proposed a New-rows write, every column, `columns`, the one Key it
    is sure to keep, as it adds a row differing in any column from those the table holds
    (Toolbox 8.10, ticket 12); or, where it is proposed a Newest-version write, the Key its
    script kept one row for, `newest`'s, with its Partition columns (Toolbox 8.11, ticket
    03), as the write keeps one row for each of those in each Partition."""
    if write == TableWrite.NEW_ROWS:
        return (columns,)
    if newest is not None:
        return ([*newest.key, *(column for column in partitions if column not in newest.key)],)
    return proposed_keys(built, partitions)


def _columns_of_a_statement(statement: Statement, first: converting.BatchStatement,
                            types: dict[str, dict[str, str]]) -> dict[str, str]:
    """The columns `first`'s query gives and their types, by the Statement convert made of it:
    "" for each it doesn't tell, and for each that `types` leaves untold."""
    columns = {name: column._type or "" for column, name in statement._outputs}
    for name, kind in converting.types_of_untold_reads(first, types).items():
        if name in columns:
            columns[name] = kind
    stacks = converting.holds_a_stack(first)
    if stacks or "double" in columns.values():
        # A Statement takes a number typed with a point for a float, which Hive doesn't, and a
        # Stack takes the type of a branch that tells one, where Hive takes each branch's.
        told = converting.typed_selected_columns(first, types)
        columns.update({name: told.get(name, "") for name, kind in columns.items()
                        if stacks or kind == "double"})
    return columns


def conversion_columns(table: str, ordered: list[converting.BatchStatement],
                       first: converting.BatchStatement,
                       statement: Statement | UncheckedStatement | None,
                       query: Callable[[str], pd.DataFrame] | None,
                       types: dict[str, dict[str, str]]
                       ) -> tuple[dict[str, str], list[str]]:
    """A batch table's columns and types, and its partition columns: its CREATE's when the
    batch has one, or DESCRIBE's of the original its INSERT fills; else its query's, each type
    the query doesn't tell taken from DESCRIBE, through your query, and "" for each neither
    tells. `types` gives each of the Project's tables' columns, "" for a type not told: a query
    kept whole as Hive tells its types from them, and a Statement none of a column that reads
    one not told, as the file it read gives that one as text until you answer."""
    create = converting.create_of(ordered, table)
    if create is not None:
        return converting.created_columns(create)
    if first.described is not None:
        return first.described.columns, first.described.partitioned_by
    columns: dict[str, str] = {}
    if isinstance(statement, Statement):
        columns = _columns_of_a_statement(statement, first, types)
    else:
        # A Statement that didn't build, or one kept whole as Hive: the names its SELECT
        # gives, typed from the tables it reads.
        columns = converting.typed_selected_columns(first, types)
    partitions = converting.insert_partitions(first)
    for column in partitions:
        columns.setdefault(column, "")
    if query is not None and (not columns or "" in columns.values()):
        # The names stay the script's: a column only the warehouse's table has isn't written.
        names_given = bool(set(columns) - set(partitions))
        for column, kind in described_columns(table, query).items():
            if column in columns or not names_given:
                columns[column] = columns.get(column) or kind
    if isinstance(statement, Statement) and "" in columns.values():
        # Python can't type a number typed with a point beside a decimal; Hive's rules can.
        told = converting.typed_selected_columns(first, types)
        for column in set(columns) - set(partitions):
            columns[column] = columns[column] or told.get(column, "")
    own = {name: kind for name, kind in columns.items() if name not in partitions}
    return {**own, **{name: columns[name] for name in partitions}}, partitions


def hive_given(call: str, hive: object, file: object) -> str:
    """The Hive to convert: `hive` from its first line of Hive, ending on one line break, or
    the text of `file`, a path from the folder you're working in; refused when neither or both
    are given, or it isn't text."""
    if (hive is None) == (file is None):
        given = "no Hive"
        if hive is not None:
            given = "both the Hive and file="
        refuse(
            what=f"{call} was given {given}.",
            why="It reads one Hive query: the text you pass, or the file you name.",
            fix='Pass the Hive as text, pasted between triple quotes, or file="report.hql", '
            "not both.",
            error=ValueError,
        )
    if file is not None:
        path = working_folder() / Path(file)
        if not path.is_file():
            refuse(
                what=f"{call}: there is no file {path}.",
                why="file= names a .hql or .sql file, from the folder you're working in, or "
                "from the Project's top.",
                fix="Check the path, or paste the Hive in as text instead.",
                error=FileNotFoundError,
            )
        # utf-8-sig, since an editor that saves a byte-order mark puts one at its start.
        return path.read_text(encoding="utf-8-sig")
    if not isinstance(hive, str) or not hive.strip():
        refuse(
            what=f"{call} was given {hive!r} where the Hive goes.",
            why="It reads Hive text, a query someone wrote.",
            fix="Paste the Hive between triple quotes: HIVE = \"\"\"SELECT ...\"\"\".",
            given=hive, call=call,
        )
    # From its first line of Hive: pasted after HIVE = """ and a line break, its first line is
    # empty, and each line number the batch gives would be one off from the person's. It ends
    # on one line break, as a file does, however its closing quotes were placed.
    return re.sub(r"\A(?:[ \t]*\r?\n)+", "", hive).rstrip() + "\n"
