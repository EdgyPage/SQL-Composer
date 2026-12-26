"""Turn Hive scripts into Saved tables, in the order their queries read one another."""

from __future__ import annotations

import ast
import contextlib
import re
import warnings
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import NoReturn

import pandas as pd

from . import converting, pivot_filters, script_events, workbook_conversion
from .. import project, saved_tables
from .converting import BatchStatement, OwnWords
from ..core.describe import INPUT_FORMATS, Description
from ..core.refusals import refuse
from ..sql_builder.core.shared import (
    QUOTED_OR_COMMENT, counted, escaped_literal, in_words, items_of, python_literal,
    singular_or_plural, split_table_name,
)
from ..core.tables import FILE_FORMATS, PURGE, table_node
from ..sql_builder.core.writing import hive_text
from ..project import NO_SUCH_TABLE, in_small_letters
from ..project_files import ORIGINAL_DATABASE, TABLE_FILE_ENDS
from ..lineage.project_lineage import table_files
from ..project_shared import one_line_message
from ..running import to_hive
from ..table_files import saved_table_call
from .adding import check_sources_import, source_from_warehouse, source_text
from .carried import (
    Carried, FileBefore, LogicToday, carry_over, decision_read, file_before, lines_of,
    logic_today,
)
from .older_rows import (
    FromBefore, columns_given_by, line_of_other_columns, lines_of_rows_from_before,
)
from .files import (
    WrittenFiles, archive_replaced, files_answered_overwrite, files_to_write, project_file,
    given_file, project_folder, put_back_written_files, record_lineage, table_path, write_file,
)
from ..decision_types import TableKind, TableWrite, location_under
from .scripts import (
    MOST_OPT_OUTS, conversion_columns, conversion_plan, described_table, fold_staging_tables,
    hive_given,
    proposed_keys_of_write, scripts_beside_the_notebook, scripts_given, target_columns,
)
from ..project_databases import database_name, dev_database, file_format_of, location_root

# Files convert never asks about, each with the files it belongs to. It moves to
# admin/removed/ when one of those is written again: compare's report is about the logic and the
# original it read, and the Hivevars are for the .hql beside them.
OUT_OF_DATE_WITH = {".compare.md": (".py", ".original.hql"), ".hivevars": (".hql",)}

# The file format of a CREATE that converting.created_storage finds neither ORC nor PARQUET in:
# STORED AS TEXTFILE, or STORED AS INPUTFORMAT and the class that reads it, as SHOW CREATE
# TABLE prints it. Quoted text and comments are matched first, to be skipped.
_STORED_AS_IN_HIVE = re.compile(
    rf"{QUOTED_OR_COMMENT.pattern}"
    r"|\bSTORED\s+AS\s+(?P<format>INPUTFORMAT\s+'(?P<reader>[^']*)'|\w+)",
    re.IGNORECASE)


def convert(name: str, hive: str | None = None, *, file: str | None = None,
            files: str | list[str] | None = None,
            query: Callable[[str], pd.DataFrame] | None = None,
            database: str = "default", rename: dict[str, str] | None = None,
            overwrite: dict[str, str] | None = None,
            staging: dict[str, str] | None = None) -> None:
    """Turn Hive into local files for Saved tables. The warehouse stays unchanged.

    Fill in DEV in admin/databases.py, then run convert in the Project folder or admin/.
    DEV names the Database for the new tables. With DEV set to mart_dev, this call writes
    tables/mart_dev/slow.py and the Hive it generates, slow.hql, beside it.

    convert("slow", "SELECT job_id FROM ops.events WHERE minutes > 30", query=query)

    A SELECT on its own becomes a Rebuilt table. Its write() uses INSERT OVERWRITE so
    each run replaces the previous result. If the source is already in tables/, you can
    leave out query. Otherwise, pass your query function to read its columns with DESCRIBE.
    Pass database="ops" to read FROM events in the input as FROM ops.events.

    convert("daily", file="jobs.hql") reads a script. Give files=["jobs.hql", "days.hql"]
    for several, or files=[] for all .hql files here. A SELECT at the end on its own takes
    the name daily for one script or the file's name without .hql for several. An INSERT
    INTO ops.jobs SELECT ... makes jobs_ops. Pass rename={"ops.jobs": "my_jobs"} to change it.

    Each .original.hql holds that table's original statements. If a script makes a
    temporary Staging table for its Final query, convert can put its query in WITH instead
    of making a separate table file. That WITH goes in the Final query's .original.hql too.
    With database="ops", convert records ops in a comment at the top of .original.hql
    when a name like events needs it. That lets compare read FROM events as FROM ops.events.
    To keep a Staging table as its own file, pass staging={"ops.stage": "keep"}.

    If a file exists, convert stops before writing. Copy the printed OVERWRITE dictionary,
    change "overwrite" to "keep" for each file to leave alone and run again with
    overwrite=OVERWRITE. Keeping slow.py and replacing slow.hql exports your edits from
    slow.py. Each replaced file goes to admin/removed/. Replacing the .py or .original.hql
    also moves the compare report, slow.compare.md, there. Replacing the .hql also moves
    slow.hivevars, the file of its Hivevar values, there.

    A new slow.py takes over what you recorded in the one it replaces, where it still applies:
    key=, does_not_add_up=, compression= and the like, and your answers to Decisions. convert
    prints what it carried over, what it couldn't and why. It never carries over a change to
    the logic: it says that the old file's differs, and where that file is.

    Review the logic and answer the Decision lines in the .py. For a History table, WRITE
    records how rows are added. "append" adds every row, "replace_partition" replaces the
    Partitions those rows belong to, "new_rows" adds only missing rows and "newest_version"
    keeps the highest version per Key and Partition. write() does what your Hive did: edit it
    only if you want another way of adding rows.

    For a Script tag such as <PARM="PERIOD_END"/>, give the Hive text to put in its place.
    Until you do, hive() shows the tag, and create(execute) and write(execute) send nothing.
    For a date, write PERIOD_END = "'2026-09-24'" so Hive gets the single quotes.
    For a tag inside quotes, as in '<PARM="PERIOD_END"/>', write PERIOD_END = "2026-09-24".

    To use the Run day instead, edit the .py between the two run_value imports.
    Define a function above the Decision line and change the line as shown.

    import datetime
    from sqlglot_composer import today

    def period_end() -> datetime.date:
        return today()

    PERIOD_END = run_value(period_end)

    Each Statement calls period_end() with no arguments. In a Scheduled run, today()
    gives the Run day. Use project.write_decision(...) only for fixed values.

    For a column without a name, replace None with the proposed name or one of your own.
    COLUMN_1_NAME asks about the first unnamed SELECT item. If it is the second column
    in the Saved table, its type question is COLUMN_2_TYPE.

    convert prints what a file does differently from your Hive. It names each write it left
    out, each calculation that may give other rows and the column that looks like the Key. It
    counts the opt-outs it added and names their files, where each has a # CONVERSION: line
    above it. An opt-out is a keyword, such as many_matches=True, that turns one of the
    Toolbox's checks off. A statement that Hive itself would refuse for its types, such as
    one comparing a bigint column with a string column, is left out and named, and the tables
    beside it convert.

    Hive fills a table by position, not by name: the first value a SELECT gives goes to the
    table's first column. convert does the same, and prints each value that is named as one
    of the table's columns and went to another. Several INSERTs into one table become one
    write(). Where that might not save the same rows, convert stops, names both lines and
    says how to change the script. If only old rows in other Partitions differ, as when the
    script empties the table first, convert prints that write() keeps them and goes on. Some of
    these messages show code to copy. Where that code holds "...", as in
    equals(table.dt, "..."), write the value the message names, such as the one
    ${hivevar:d} has on the run you are doing.

    A Database or table named by a variable, as in ${hivevar:src}.orders, takes its name from
    the script's SET line. convert reads past ADD JAR, CREATE DATABASE and DESCRIBE. It
    converts a DELETE of whole Partitions, and an ALTER TABLE ... RENAME TO of a table the
    script builds.

    An Unchecked statement keeps the Hive as text. The Toolbox's Guards, the checks it makes
    before sending, do not check it.
    convert keeps a query this way when the Toolbox can't read or write it, and the REVIEWED
    Decision line says which statement it is and why.
    If the query is incomplete, fix the input and convert again, replacing the .py.
    Or fix both copies of the query in the .py, in converted() for the preview and write()
    for the INSERT. If COLUMNS is waiting, list the output names and Hive types in SELECT
    order. Set REVIEWED = True once you have checked both copies.

    Save your answers, then run print(project.check()), as admin/workbench.ipynb does, to
    find open Decisions and each .hql behind its .py. The check needs no restart. For the
    example above, set table = project.table("mart_dev.slow") and run table.export() to
    refresh slow.hql.
    Run table.lineage() and open the HTML path it returns to see its steps drawn.
    """
    name, database = in_small_letters(name), in_small_letters(database)
    call = f"convert({python_literal(name)}, ...)"
    root = project_folder(call)
    dev = in_small_letters(dev_database(root, call))
    _check_tables_given("staging", staging, "keep")
    _check_tables_given("rename", rename, "my_jobs")
    if isinstance(name, str) and "." in name:
        short = python_literal(split_table_name(name)[1])
        refuse(what=f"{call} was given a Database with the table's name.",
               why=f"convert writes each table to your Dev Database, {dev}, so it takes the "
               "table's name alone.",
               fix=f"Write convert({short}, ...). To say which Database the Hive reads, pass "
               "database=.", error=ValueError)
    table_path(f"{dev}.{name}")
    scripts = _conversion_scripts(call, root, hive, file, files)
    try:
        described = None
        if query is not None:
            described = partial(described_table, query=query)
        choices = {in_small_letters(table): choice for table, choice in (staging or {}).items()}
        statements = statements_to_convert(call, scripts, database, name, choices, described)
        new_names = {in_small_letters(table): name_in_dev(in_small_letters(new), dev, call)
                     for table, new in (rename or {}).items()}
        _, ordered = conversion_plan(call, statements, dev, new_names)
        unread_lines = script_events.settle_reads(ordered, database, [
            table for table, choice in choices.items() if choice == converting.KEEP])
        names = converting.dev_names(statements, dev, new_names)
        if names:
            save_conversion(root, ordered, names, database, query, overwrite, call)
        if unread_lines:
            print("\n".join(unread_lines))
    except converting.ConversionRefused as why:
        refuse(what=f"{call} {why.what}.", why=f"{why}.", fix=f"{why.fix}.", error=ValueError)


def statements_to_convert(call: str, scripts: list[tuple[str, str]], database: str, name: str,
                          staging: dict[str, str],
                          described: Callable[[str], Description | None] | None
                          ) -> list[BatchStatement]:
    """The scripts' statements, each Staging table folded or kept as `staging` says, refused
    where one can't be converted. A query alone writes the table `name`."""
    target = f"{database}.{name}"
    statements = converting.batch_statements(scripts, database, target, described)
    fold_staging_tables(call, statements, staging, database)
    queries = [each for each in statements if each.kind != converting.SETTING]
    if len(queries) == 1 and queries[0].note.startswith(converting.UNREAD):
        first = queries[0]
        if re.match(r"\s*SELECT\b", first.text, re.IGNORECASE):
            first.kind, first.table = converting.QUERY, target
    check_conversion_statements(statements)
    return statements


def _check_tables_given(argument: str, given: object, example: str) -> None:
    """Refuse anything but a dictionary for staging= or rename=."""
    if given is None or isinstance(given, dict):
        return
    refuse(what=f"convert needs a dictionary for {argument}=, and was given "
           f"{python_literal(given)}.",
           why="Each answer goes with the table it is for.",
           fix=f'Write {argument}={{"ops.jobs": "{example}"}}, with a table of your Hive.',
           error=TypeError)


def name_in_dev(new: str, dev: str, call: str) -> str:
    """A name rename= gives, without the Dev Database, which every converted table is in. One
    in another Database is refused."""
    if not isinstance(new, str) or "." not in new:
        return new
    database, short = split_table_name(new)
    if database != dev:
        refuse(what=f"{call} was asked to name a table {new}.",
               why=f"convert writes each table to your Dev Database, {dev}.",
               fix=f"Give the table's name alone, {python_literal(short)}. table.promote() "
               "copies it to your Prod Database.", error=ValueError)
    return short


def _check_no_workbook(call: str, files: list[object]) -> None:
    """Send a Formula workbook to convert_workbook, as its bytes hold no Hive to read."""
    for each in files:
        given = Path(str(each))
        if (workbook_conversion.is_workbook(given.name)
                or given.suffix.lower() == workbook_conversion.OLD_WORKBOOK):
            refuse(what=f"{call} was given {given.name}, a Formula workbook.",
                   why="convert reads Hive scripts, saved as text.",
                   fix=f"Run convert_workbook({python_literal(each)}, database=..., "
                   "query=query) for it.", error=ValueError)


def _conversion_scripts(call: str, root: Path, hive: str | None, file: str | None,
                        files: str | list[str] | None) -> list[tuple[str, str]]:
    """The scripts as (name, Hive), read in the notebook's folder or from the Project's
    top."""
    given = [file, *items_of(files)]
    _check_no_workbook(call, [each for each in given if each is not None])
    if files is None or files == [] and (hive is not None or file is not None):
        text = hive_given(call, hive, file and str(given_file(root, file)))
        return [(Path(file).name if file else "given.hql", text)]
    if hive is not None or file is not None:
        refuse(what=f"{call} got files= as well as another script.",
               why="files= already names every script to read.",
               fix="Give Hive text, file= or files= on its own.", error=ValueError)
    if files == []:
        files = scripts_beside_the_notebook(call)
    return scripts_given(call, [str(given_file(root, each)) for each in items_of(files)])


# The table a CREATE or INSERT names, in Hive sqlglot can't read.
_WRITTEN_TABLE = re.compile(
    r"\s*(?:CREATE\s+(?:\w+\s+)*?(?:TABLE|VIEW)|INSERT\s+(?:OVERWRITE|INTO)(?:\s+TABLE)?)\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?([\w.`]+)", re.IGNORECASE)


def check_conversion_statements(statements: list[BatchStatement]) -> None:
    """Report a statement with no table to save before writing anything."""
    for each in statements:
        if each.kind == converting.OTHER and each.note.startswith(converting.UNREAD):
            found = _WRITTEN_TABLE.match(each.text)
            writes = f", which writes {found[1].replace('`', '')}" if found else ""
            refuse(what=f"convert can't read {each.where()}{writes}.",
                   why=f"{each.note}.",
                   fix="Correct that statement in a copy of the script, or leave it out, then "
                   "convert the copy.", error=ValueError)
        if each.note == converting.SELECT_ALONE:
            refuse(what=f"{each.where()} is a SELECT on its own, and isn't the script's last "
                   "statement.",
                   why="convert makes a table of a script's last SELECT, named for the script. "
                   "It can't tell what to name an earlier one, or whether it was only a look "
                   "at the rows.",
                   fix="To keep it, save it in a .hql file of its own, named for the table you "
                   "want, and give every file in files=[...]. If it was only a look, leave it "
                   "out of a copy of the script.", error=ValueError)
        if each.kind == converting.OTHER:
            refuse(what=f"convert couldn't save {each.where()}.",
                   why=f"This statement has no table to write. {each.note or each.text[:80]}",
                   fix="In a copy of the script, leave out that statement or write its query "
                   "as a SELECT, then convert the copy.", error=ValueError)
        if each.kind in converting.MAKES and not each.table:
            refuse(what=f"{each.where()} names no table.",
                   why="convert needs a table name to choose the file for this write.",
                   fix="Give the target as a Database and table name, such as reports.jobs.",
                   error=ValueError)
    if not any(each.kind in converting.MAKES for each in statements):
        refuse(what="There is no query or table to save.",
               why="convert makes a Saved table from a query, CREATE TABLE or INSERT.",
               fix="Give the script that reads or writes your rows.", error=ValueError)
    clash = converting.query_named_like_another(statements)
    if clash:
        refuse(what=f"The query at {clash.where()} would be named {clash.table}.",
               why="The scripts already read or write a table of that name.",
               fix="Choose another name in convert, or rename that script if you gave several.",
               error=ValueError)


def _check_generated_name(original: str, name: str,
                          imports: set[str] | None = None) -> None:
    """The table and each function or Decision in its file need distinct names."""
    short = split_table_name(name)[1]
    reserved = converting.SAVED_FUNCTIONS | {
        "create_table", "statement", "list", "KIND", "WRITE", "SavedTable",
    }
    if short in reserved or short in (imports or set()):
        refuse(what=f"convert would use {short} twice in {name}'s file.",
               why="The table and its logic need different Python names.",
               fix=f'Choose a different name, such as rename={{{python_literal(original)}: '
               f'"{short}_report"}}.', error=ValueError)


def _table_paths(name: str) -> list[str]:
    """The three files convert writes for a table, in one order to check and to write."""
    path = Path(table_path(name))
    return [path.with_suffix(end).as_posix() for end in TABLE_FILE_ENDS
            if end not in OUT_OF_DATE_WITH]


def _files_out_of_date(root: Path, names: list[str], choices: dict[str, str]) -> list[str]:
    """The compare report and Hivevars already beside each table that go with a file this
    conversion writes."""
    found = []
    for name in names:
        path = Path(table_path(name))
        for end, belongs_to in OUT_OF_DATE_WITH.items():
            relative = path.with_suffix(end).as_posix()
            owners = [path.with_suffix(owner_end).as_posix() for owner_end in belongs_to]
            if not choices.keys().isdisjoint(owners) and project_file(root, relative).is_file():
                found.append(relative)
    return found


def save_conversion(root: Path, ordered: list[BatchStatement], names: dict[str, str],
                    database: str, query: Callable[[str], pd.DataFrame] | None,
                    overwrite: dict[str, str] | None, call: str, *,
                    samples: dict[str, dict[str, str]] | None = None,
                    workbook_decisions: dict[str, str] | None = None) -> None:
    """Check all paths together. A failure on the last table puts back even the first."""
    workbook_decisions = workbook_decisions or {}
    sources = converting.tables_read_as_they_were(ordered, names)
    paths = [*_paths_of_tables(names), *_source_files_to_add(root, sources, names)]
    choices = files_to_write(root, paths, overwrite, call)
    lines = [f"Kept {path}." for path in paths if path not in choices]
    left_out: list[str] = []
    had, named = {}, {}  # the columns of each file replaced, and those with rows to mend
    if choices:
        opened = project.Project(root)
        action, _, _ = call.partition("(")
        with put_back_written_files(root, action, in_words(list(names.values()))) as files:
            _forget_table_modules(opened, [*sources, *names.values()])
            before = _files_before(opened, names, choices)
            had, named = _columns_before(opened, before), _rows_from_before(root, list(before))
            lines += archive_replaced(files, [
                *files_answered_overwrite(choices),
                *_files_out_of_date(root, list(names.values()), choices)])
            types = _add_conversion_sources(opened, files, sources, query, call, lines,
                                            samples or {})
            events = script_events.ScriptEvents(ordered, database)
            events.note_reads()
            earlier = {}
            guessed_types = {name for name, columns in types.items() if "" in columns.values()}
            opt_outs: dict[str, list[str]] = {}
            for original in script_events.tables_in_order(ordered):
                workbook_decision_lines = workbook_decisions.get(names[original])
                table = _ConversionTable(original, ordered, names, database, events, files,
                                         workbook_decision_lines, earlier, guessed_types,
                                         before.get(names[original]))
                try:
                    lines += table.save(opened, choices, types, query)
                except _LeftOut as refused:
                    if len(left_out) == len(names) - 1 or table.is_read_by_another():
                        refused.stop()
                    left_out.append(table.name)
                    files.put_back_files([root / path for path in _table_paths(table.name)])
                    lines = _without_moves_of(table.name, lines)
                    lines.append(refused.left_out_line())
                    continue
                earlier[table.name] = table.converted
                opt_outs[table_path(table.name)] = table.opt_outs
            files.log_lines += _notes_of_rows_from_before(opened, named, left_out)
            lines += [*_line_of_opt_outs(opt_outs), *record_lineage(files, call)]
    written_tables = [name for name in names.values() if name not in left_out]
    lines += _conversion_decisions(root, written_tables)
    lines += _lines_of_rows_from_before(root, [each for each in written_tables
                                               if each in named])
    lines += _lines_of_other_columns(root, ordered, names, had, [*named, *left_out])
    print("\n".join(lines))


def _paths_of_tables(names: dict[str, str]) -> list[str]:
    """The files of each table to make, by its original's name, once its own is checked."""
    paths = []
    for original, name in names.items():
        _check_generated_name(original, name)
        paths.extend(_table_paths(name))
    return paths


def _files_before(opened: project.Project, names: dict[str, str], choices: dict[str, str]
                  ) -> dict[str, FileBefore]:
    """Each table's file about to be replaced, by the table's name, as it is on disk."""
    replaced = [name for name in names.values()
                if choices.get(table_path(name)) == "overwrite"]
    if not replaced:
        return {}
    with project.files_read_afresh(opened.root):
        return {name: file_before(opened, name) for name in replaced}


def _columns_before(opened: project.Project, replaced: Iterable[str]) -> dict[str, Description]:
    """The columns each file about to be replaced gives its table, but for one that no longer
    imports."""
    found = {}
    with project.files_read_afresh(opened.root):
        for name in replaced:
            with contextlib.suppress(Exception):
                found[name] = columns_given_by(opened.table(name))
    return found


def _rows_from_before(root: Path, replaced: list[str]) -> dict[str, FromBefore]:
    """Each table about to be made again that an older Toolbox's convert got wrong, and each
    prod copy of one, by its name."""
    # older_conversions.py reads a script as this file does.
    from .older_conversions import has_older_batches, rows_from_before

    if not replaced or not has_older_batches(root):
        return {}
    with project.files_read_afresh(root):
        return rows_from_before(root, table_files(root).tables, replaced)


def _notes_of_rows_from_before(opened: project.Project, named: dict[str, FromBefore],
                               left_out: list[str]) -> list[tuple[str, str]]:
    """What the log is to hold of each of those tables made again, by its name."""
    notes = []
    for name, before in named.items():
        made = before.dev or name  # A prod copy gets its dev table's new file.
        if made not in left_out:
            notes.append((name, before.note(opened.table(made))))
    return notes


def _lines_of_rows_from_before(root: Path, names: list[str]) -> list[str]:
    """What to run for the rows those tables saved before."""
    if not names:
        return []
    with project.files_read_afresh(root):
        opened = project.Project(root)
        return lines_of_rows_from_before(root, [opened.table(name) for name in names])


def _lines_of_other_columns(root: Path, ordered: list[BatchStatement], names: dict[str, str],
                            had: dict[str, Description], passed_over: list[str]) -> list[str]:
    """What to run for each table made again, but for those `passed_over`, whose file before
    gave it other columns, `had`: the table in the warehouse still has those, if it was
    created."""
    queries = {each.table for each in ordered if each.kind == converting.QUERY}
    originals = {name: "" if original in queries else original
                 for original, name in names.items()}
    lines = []
    with project.files_read_afresh(root):
        opened = project.Project(root)
        for name, columns in had.items():
            if name in passed_over:
                continue
            to_run = line_of_other_columns(opened.table(name), columns, originals[name])
            if to_run:
                lines.append(f"{name}: the file before gave it other columns, and create() "
                             "leaves a table that is there as it is. If you had created "
                             f"{name}, then: {to_run}")
    return lines


def _source_files_to_add(root: Path, sources: list[str], names: dict[str, str]) -> list[str]:
    """Each source's file the Project hasn't yet. Refused where a new table has its name, or
    Python can't import it by its own."""
    check_sources_import(sources, "convert a copy of your script that reads the view in its "
                         "place")
    paths = []
    opened = project.Project(root)
    for source in sources:
        relative = table_path(_name_in_its_file(opened, source))
        if source in names.values():
            refuse(what=f"convert would save a table as {source}, also a source.",
                   why="The two tables need different files.",
                   fix="Use rename= to give the Saved table another name.", error=ValueError)
        if not project_file(root, relative).is_file():
            paths.append(relative)
    return paths


def _line_of_opt_outs(opt_outs: dict[str, list[str]]) -> list[str]:
    """How many opt-outs convert added to each table's file, `opt_outs`, and where to look:
    each says its own by the clause it is in."""
    count = sum(map(len, opt_outs.values()))
    if not count:
        return []
    paths = [path for path, added in opt_outs.items() if added]
    return [f"convert added {counted(count, 'opt-out')} to turn warnings off, so that each "
            f"query builds. Check each at its # CONVERSION: line in {in_words(paths)}."]


def _without_moves_of(name: str, lines: list[str]) -> list[str]:
    """`lines` without those saying a left-out table's files were moved to admin/removed/, such
    as "Moved tables/mart_dev/slow.hql to ...", as its files are back in place."""
    without_ending = Path(table_path(name)).with_suffix("").as_posix()
    moved_its_file = f"Moved {without_ending}."
    return [line for line in lines if not line.startswith(moved_its_file)]


def _conversion_decisions(root: Path, names: list[str]) -> list[str]:
    """Show where to answer open Decisions and how to refresh each affected export."""
    lines = []
    waiting = []
    for name in names:
        relative = table_path(name)
        pending = project.open_decision_lines(root / relative, relative)
        if pending:
            lines += pending
            waiting.append(name)
    if waiting:
        lines.append("Save your answers, then run print(project.check()), as "
                     "admin/workbench.ipynb does.")
        lines.append("To replace each .hql with the Hive from its edited .py, run the "
                     "matching call below.")
        for name in waiting:
            lines.append(f"project.table({python_literal(name)}).export()")
    return lines


def _add_conversion_sources(opened: project.Project, files: WrittenFiles,
                            sources: list[str],
                            query: Callable[[str], pd.DataFrame] | None,
                            call: str, lines: list[str],
                            samples: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """Use existing sources as they are, adding only those absent from the Project."""
    types = {}
    for name in sources:
        name_in_file = _name_in_its_file(opened, name)
        relative = table_path(name_in_file)
        path = opened.root / relative
        if not path.is_file():
            source, notes = _source_to_add(name, path, relative, query, call,
                                           samples.get(name))
            written = write_file(files, relative, source_text(source))
            lines += [written, *notes]
            files.log_lines.append((name, written))
        types[name] = _types_told(opened, name_in_file)
    return types


def _name_in_its_file(opened: project.Project, name: str) -> str:
    """A table's name as its file spells it: Hive reads any capitals, and Python imports a file
    by its own. As it is given for one with no file yet."""
    return project.name_its_file_has(opened, name) or name


def _forget_table_modules(opened: project.Project, tables: list[str]) -> None:
    """Have the next import of each of these tables read its file."""
    saved_tables.forget_written_modules(
        opened.root / table_path(_name_in_its_file(opened, name)) for name in tables)


def _import_by_its_file(opened: project.Project, line: str) -> str:
    """An import of a table, such as from tables.ops.job_runs import job_runs as r, by the name
    its file has, such as ops.Job_Runs, in an upgraded Project."""
    _, module, _, short, *alias = line.split()
    name = module.removeprefix("tables.")
    name_in_file = _name_in_its_file(opened, name)
    if name_in_file == name:
        return line
    short_in_file = split_table_name(name_in_file)[1]
    return (f"from tables.{name_in_file} import {short_in_file} "
            f"{' '.join(alias or ['as', short])}")


def _source_to_add(name: str, path: Path, relative: str,
                   query: Callable[[str], pd.DataFrame] | None, call: str,
                   sample: dict[str, str] | None) -> tuple[Description, list[str]]:
    """A source as the warehouse describes it, or as `sample`, the workbook's cells, suggests
    when you gave no query or the warehouse has no such table."""
    check_types = f"Check the types in {relative}. The workbook's cells suggested them."
    if query is None and sample is not None:
        return Description(name, sample), [check_types]
    try:
        return source_from_warehouse(name, path, query, call)
    # Your query can raise any type for a table that isn't there, so its words tell. Any
    # other error, such as a lost connection, is yours to see: no types are guessed for it.
    except Exception as error:
        if not NO_SUCH_TABLE.search(str(error)):
            raise
        why = one_line_message(error).rstrip(".")
        if sample is None:
            refuse(what=f"The warehouse has no table {name}, which your Hive reads.",
                   why="convert reads each source's columns with DESCRIBE, and the warehouse "
                   f"answered: {why}.",
                   fix=f"Correct {name} in a copy of the script, both its Database and its "
                   "table, then convert the copy. For a table your Hive names without a "
                   "Database, pass database= to convert.", error=ValueError)
        return Description(name, sample), [
            f"The warehouse couldn't describe {name}: {why}. If the workbook samples another "
            f'table, convert again with sources={{{python_literal(name)}: "ops.my_table"}}.',
            check_types]


class _LeftOut(Exception):
    """A statement convert makes no table of: the table it writes is left out, or the whole
    Conversion stops."""

    def __init__(self, statement: BatchStatement, refusal: Exception) -> None:
        self.statement = statement
        self.refusal = refusal
        super().__init__(f"{statement.where()} writes {statement.table}, and "
                         f"{one_line_message(refusal)}")

    def left_out_line(self) -> str:
        """What convert prints of it beside the tables it wrote."""
        raise NotImplementedError

    def stop(self) -> NoReturn:
        """Refuse the whole Conversion for it."""
        raise NotImplementedError


class _CantBeKept(_LeftOut):
    """A statement convert can neither write as Python nor keep as Hive."""

    def left_out_line(self) -> str:
        return (f"Left out {self.statement.table}, as convert can't write it: "
                f"{str(self).rstrip('.')}. {self._fix()}")

    def _fix(self) -> str:
        return "In a copy of the script, write that part another way, then convert the copy."

    def stop(self) -> NoReturn:
        refuse(what=str(self), why="convert can neither write this statement as Python nor "
               "keep it as your Hive has it.", fix=self._fix(), error=ValueError)


class _HiveRefusesIt(_LeftOut):
    """A statement Hive itself refuses, so there is nothing to keep."""

    def left_out_line(self) -> str:
        return (f"Left out {self.statement.table}, as Hive would refuse it: "
                f"{str(self).rstrip('.')}. Copy that statement alone into a "
                "new file, correct it there, then convert that file.")

    def stop(self) -> NoReturn:
        """Refuse the Conversion for it, with the engine's own reason and fix."""
        parts = re.search(r"Why it matters:\s*(.+)\n\s*Usual fix:\s*(.+)", str(self.refusal))
        why, fix = parts.groups() if parts else ("", "")
        refuse(what=str(self), why=why, fix=fix, error=type(self.refusal))


def _check_query_inputs(first: BatchStatement, converted: converting.ConvertedQuery) -> None:
    """Name the source still needed to build this query."""
    if converted.missing:
        missing = in_words(converted.missing)
        refuse(what=f"{first.where()} needs a Table reference for {missing}.",
               why="convert needs the columns of every source this query reads.",
               fix="Check the source names. Add a missing source with "
               f"add_table({python_literal(converted.missing[0])}, query), then convert again.",
               error=ValueError)


def _script_tag_lines(converted: converting.ConvertedQuery, short: str) -> list[str]:
    """Keep each Script tag under its original name in TAGS, even when its Decision
    needs a different Python name. A missing answer leaves the tag visible in the Hive."""
    if not converted.tag_is_quoted:
        return []
    taken = converted.names | {"KIND", "WRITE", "TAGS", "COLUMNS", "REVIEWED", short,
                               "INSERT_OVERWRITE", "INSERT_INTO", "SELECT", "FROM"}
    taken.update(name for name, _ in converted.constants)
    lines, entries = [], []
    for number, (name, quoted) in enumerate(converted.tag_is_quoted.items(), start=1):
        decision = project.script_tag_decision(name, number, taken)
        taken.add(decision)
        how = 'Use "5" for a number. For a date, keep the single quotes in "\'2026-09-24\'".'
        if quoted:
            how = 'Hive already has quotes. Use "2026-09-24" without single quotes.'
        lines.append(f"{decision} = None  {project.OPEN_DECISION} Script tag "
                     f"{project.decision_tag(name)}. {how} For a Run value, write "
                     "run_value(your_function) here in the .py.")
        entries.append((name, decision))
    return ["", "# Keep Script tag Decisions between the two run_value imports.",
            "# Here run_value saves your function. Each Statement calls it with no arguments.",
            "from sqlglot_composer import script_tag_function as run_value",
            "", "# To use the Run day, uncomment the example and replace None on the",
            "# tag's line below with run_value(period_end) in this file.",
            "# import datetime",
            "# from sqlglot_composer import today",
            "#",
            "# def period_end() -> datetime.date:",
            "#     return today()",
            "", *lines, "", *project.script_tag_answer_lines(entries), "",
            "# From here on, run_value calls the function and gives a Column for the logic.",
            "from sqlglot_composer import run_value"]


def _review_and_tags(converted: converting.ConvertedQuery, short: str, where: str) -> str:
    """A separate review for a query kept whole, even if all its types are known, naming
    `where` it is in the scripts and why it was kept."""
    lines = []
    if converted.kept_whole:
        because = " ".join(converted.kept_because.split()).rstrip(".")
        lines.append(f"REVIEWED = None  {project.OPEN_DECISION} {where} is kept as an "
                     f"Unchecked statement: {because}. The Toolbox skips its Guards for it. "
                     "Check the Hive in converted() "
                     "and write(). If needed, fix both copies or correct the input and "
                     "convert again. Then set REVIEWED = True.")
    lines += _script_tag_lines(converted, short)
    return "".join("\n" + line for line in lines)


def _pivot_filter_lines(pieces: list[BatchStatement], table: str) -> str:
    """A Decision line for each Pivot filter a script marks, `-- Pivot filter: slicer status`,
    as Copilot writes it above the condition."""
    marked = {}  # each Pivot filter once, in the order the scripts mark them
    for piece in pieces:
        for each in [piece, *piece.folded]:
            marked.update(dict.fromkeys(pivot_filters.pivot_filters_in(each.text, table)))
    lines = []
    for number, each in enumerate(marked, start=1):
        words = " ".join(pivot_filters.pivot_filter_in_words(each).split())
        lines.append(f"\nPIVOT_FILTER_{number} = None  {project.OPEN_DECISION} With this "
                     f'Pivot filter, {words}. Replace None with "keep" to keep only those '
                     f"rows. For other rows, first edit the condition on {each.field} in this "
                     'file, then write "keep" to keep the rows your condition gives.')
    return "".join(lines)


# What each four-part refusal starts with, and what one says of a comparison Hive refuses too.
_WHAT_HAPPENED = "What happened:"
_HIVE_REFUSES = "Hive 3 refuses as an unsafe compare"

# A Database's name in the line above an original.
DATABASE_WORD = re.compile("[A-Za-z0-9_]+")


def _original_text(writes: list[BatchStatement], database: str) -> str:
    """Keep a shared FROM with just this table's INSERT. Only unqualified names
    need their Database."""
    statements = [converting.original_hive(each, database)
                  for each in writes]
    text = ";\n".join(statements) + ";\n"
    if (text.startswith(ORIGINAL_DATABASE)
            or database != "default" and any(map(converting.needs_original_database, writes))):
        if not DATABASE_WORD.fullmatch(database):
            raise converting.ConversionRefused("use letters, digits and _ for the Database")
        text = f"{ORIGINAL_DATABASE}{database}\n{text}"
    return text


def _known_types(table: saved_tables.Table) -> dict[str, str]:
    """The types this Table reference gives, "" for a column it gives none."""
    return {name: kind or "" for name, kind in table._columns.items()}


def _types_told(opened: project.Project, name: str) -> dict[str, str]:
    """The types a table's file tells the Hive reader: "" too for a column whose Decision line,
    such as COLUMN_2_TYPE, still waits on you, where the file gives "string" until then."""
    types = _known_types(opened.table(name))
    text = (opened.root / table_path(name)).read_text(encoding="utf-8-sig")
    tree = ast.parse(text)
    call = saved_table_call(tree, split_table_name(name)[1])
    for argument in call.keywords if call is not None else []:
        if argument.arg != "columns" or not isinstance(argument.value, ast.Dict):
            continue
        for column, kind in zip(types, argument.value.values):
            decision = decision_read(kind)
            if decision and project.is_decision_open(tree, decision, text):
                types[column] = ""
    return types


def moves_in_words(moves: list[tuple[int, str, str]]) -> str:
    """Each value and the column its place gave it, with its UNION's branch where it has one,
    such as "in branch 2 of its UNION, its day went to dt"."""
    by_branch: dict[int, list[str]] = {}
    for branch, name, column in moves:
        by_branch.setdefault(branch, []).append(f"its {name} went to {column}")
    parts = []
    for branch, went in by_branch.items():
        where = f"in branch {branch} of its UNION, " if branch else ""
        parts.append(f"{where}{in_words(went)}")
    return "; ".join(parts)


@dataclass
class _ConversionTable:
    """One original table and the statements that make it in Dev."""

    original: str
    ordered: list[BatchStatement]
    names: dict[str, str]
    database: str
    events: script_events.ScriptEvents
    files: WrittenFiles
    workbook_decision_lines: str | None
    earlier: dict[str, converting.ConvertedQuery]
    # The tables of the scripts, by their original names, with a type still to answer.
    guessed_types: set[str]
    before: FileBefore | None = None  # the file this one takes the place of
    converted: converting.ConvertedQuery = field(default_factory=converting.ConvertedQuery)
    # What convert says of the table: each opt-out it added, and the Key it found.
    opt_outs: list[str] = field(default_factory=list)
    key: list[str] = field(default_factory=list)
    unset_variables: dict[str, str] = field(default_factory=dict)
    # What became of what you had recorded in the file before.
    carried: Carried | None = None
    warehouse_stopped: Exception | None = None  # the last error your query stopped with

    @property
    def name(self) -> str:
        return self.names[self.original]

    def is_read_by_another(self) -> bool:
        """Whether another table of the scripts reads this one, so can't do without it."""
        return any(self.original in each.reads and each.table != self.original
                   for each in self.ordered if each.kind in converting.WRITES)

    def what_changed(self, types: dict[str, str]) -> list[str]:
        """What the table's file, whose columns have these `types`, does differently from its
        scripts, and the Key it gives."""
        relative = table_path(self.name)
        original = Path(relative).with_suffix(".original.hql").name
        lines = self.events.lines_of_left_out(self.original, self.names, original)
        lines += self.what_places_changed(types)
        lines += self.lines_of_originals_read()
        for prop, (value, setting) in self.events.properties_set(self.original).items():
            why = _why_not_a_property(prop, value, self.stored_as())
            if why and (prop.lower(), value.upper()) != ("external", "TRUE"):
                lines.append(f"{self.name}: {setting.where()} sets the table property "
                             f"'{prop}' to '{value}', and {relative} leaves it out{why}.")
        scripts_format = self.scripts_format()
        if scripts_format and scripts_format not in FILE_FORMATS:
            chosen = file_format_of(self.files.root, split_table_name(self.name)[0])
            lines.append(f"{self.name}: your Hive says STORED AS {scripts_format}, a format "
                         f"the Toolbox doesn't write, so {relative} says "
                         f"stored_as={python_literal(chosen)}.")
        lines += [f"{self.name}: {found.text}." for found in self.converted.findings
                  if found.rows_may_differ]
        if self.carried is not None and self.carried.has_key:
            return lines  # The Key you gave is said with what else was carried over.
        if self.key:
            looks = singular_or_plural(len(self.key), "looks", "look")
            key = ", ".join(map(python_literal, self.key))
            lines.append(f"{self.name}: {in_words(self.key)} {looks} like its Key, from the "
                         f"query, so convert wrote key=[{key}] in {relative}.")
        else:
            lines.append(f"{self.name}: no column looks like its Key, from the query. If you "
                         "know which columns tell its rows apart, add them as key=[...] in "
                         f"{relative}.")
        return lines

    def what_places_changed(self, types: dict[str, str]) -> list[str]:
        """Each value an INSERT or a UNION put in another column than its name says, a DESCRIBE
        answer its INSERTs don't fit, the rows write() keeps, and each variable nothing sets."""
        pieces = self.events.pieces_of(self.original)
        lines = []
        meant = ("convert did the same. If your script didn't mean that, reorder that SELECT "
                 "in a copy of the script and convert the copy.")
        for each in converting.with_folded(pieces):
            if each.names_elsewhere:
                lines.append(f"{self.name}: Hive fills a table by position, not by name, so in "
                             f"the INSERT at {each.where()}, "
                             f"{moves_in_words(each.names_elsewhere)}. {meant}")
            if each.names_in_unions:
                lines.append(f"{self.name}: Hive joins a UNION's branches by position, not by "
                             f"name, so at {each.where()}, "
                             f"{moves_in_words(each.names_in_unions)}. {meant}")
        lines += [f"{self.name}: DESCRIBE gives {self.original} the columns "
                  f"{in_words(each.misfit)}, and the INSERT at {each.where()} doesn't fit "
                  f"them: {each.why_it_misfits}. So convert took the columns from your script "
                  "alone. If the table is right, correct the INSERT in a copy of the script "
                  "and convert the copy. If the table has changed since, check columns= in "
                  f"{table_path(self.name)}." for each in self.ordered
                  if each.table == self.original and each.misfit]
        lines += self.events.lines_of_rows_kept(self.original, self.name, types)
        for setting, variable in self.unset_variables.items():
            line = f"SET {setting}=..."
            if ":" not in variable:
                line = f"{line}, which {variable} reads,"
            lines.append(f"{self.name}: no SET line in your script gives {variable} a value, "
                         f"so write() refuses to run. In your copy of the script, add {line} "
                         "above that statement, with the value it runs with, then convert it "
                         "again.")
        return lines

    def lines_of_originals_read(self) -> list[str]:
        """Each original this table reads for good, and the code that reads the one in dev."""
        relative = table_path(self.name)
        lines = []
        for read, at in self.events.originals_read_for_good(self.original).items():
            dev = self.names[read]
            line = (f"{self.name}: {at.where()} reads {read} before your script writes it, so "
                    f"{relative} reads the original, {read}, for good. ")
            if self.events.is_written_after(self.original, read):
                lines.append(line + self.how_to_keep_rows_of_before(read, at))
                continue
            line += (f"That is right until {dev} holds the rows it should read. Then read "
                     f"{dev} instead, and on each run write {self.name} first and {dev} after "
                     f"it, as your script does: written second, {self.name} would get the new "
                     "rows. A Scheduled run writes a table before those that read it, so call "
                     "these two write()s yourself. To change what it reads: ")
            opened = project.Project(self.files.root)
            imports = [each for each in self.converted.table_imports if each.startswith(
                f"from tables.{_name_in_its_file(opened, read)} import ")]
            if not imports:
                lines.append(f"{line}in {relative}, write {dev} in place of {read}.")
                continue
            variable = imports[0].rpartition(" ")[2]
            short = split_table_name(dev)[1]
            code, why = [f"from tables.{dev} import {short} as {variable}"], ""
            if self.events.reads_through_others(read, self.original):
                code = self.reference_of(read, dev, variable)
                why = ", a Table(...) as the two files can't import each other"
            lines.append("\n    ".join([f"{line}in {relative}, put this in place of the line "
                                        f"{imports[0]}{why}:", *code]))
        return lines

    def how_to_keep_rows_of_before(self, read: str, at: BatchStatement) -> str:
        """What to change where a table reads `read` both before its write and after, which no
        order of the two write()s gives it in dev: a table of its own for the rows of before."""
        dev, kept = self.names[read], f"{read}_before"
        return (f"It can't read {dev} there instead: it must be written after {dev}, whose new "
                "rows it reads too, itself or through another table. To read the rows from "
                f"before that write in dev, keep them in a table: in a copy of your script, "
                f"above {at.where()}, add DROP TABLE IF EXISTS {kept}; CREATE TABLE {kept} AS "
                f"SELECT * FROM {read}; and read {kept} in place of {read} at {at.where()}. "
                "Then convert the copy.")

    def reference_of(self, original: str, dev: str, variable: str) -> list[str]:
        """A Table reference of a table in dev, by the original's columns, as Python."""
        source = project.Project(self.files.root).table(original)
        arguments = [python_literal(dev), f"columns={dict_as_python(_known_types(source))}"]
        if source._partitioned_by:
            arguments.append(f"partitioned_by={python_literal(source._partitioned_by)}")
        return ["from sqlglot_composer import Table",
                f"{variable} = Table({', '.join(arguments)})"]

    def stored_as(self) -> str:
        """The table's file format: its script's, or its Database's where that isn't one the
        Toolbox writes."""
        found = self.scripts_format()
        if found in FILE_FORMATS:
            return found
        return file_format_of(self.files.root, split_table_name(self.name)[0])

    def scripts_format(self) -> str:
        """The file format the scripts' CREATE of the table gives: "ORC" or "PARQUET", another
        as it is written there, such as TEXTFILE, or "" for none."""
        creates = [each for each in self.ordered if each.table == self.original
                   and each.kind in (converting.CREATE, converting.CREATE_AS)]
        if not creates:
            return ""
        known = converting.created_storage(creates[0]).get("stored_as")
        if known:
            return known
        for found in _STORED_AS_IN_HIVE.finditer(creates[0].text):
            if found["format"]:
                by_reader = {reader: name for name, reader in INPUT_FORMATS.items()}
                return by_reader.get(found["reader"], found["format"])
        return ""

    def save(self, opened: project.Project, choices: dict[str, str],
             types: dict[str, dict[str, str]], query: Callable[[str], pd.DataFrame] | None
             ) -> list[str]:
        """Build from the newly written or kept .py, so its .hql matches export()."""
        relative, hql, original = _table_paths(self.name)
        root = opened.root
        lines = []
        change_lines: list[str] = []
        export = None
        writes_python = relative in choices
        if writes_python:
            logged = None
            if query is not None:
                logged = self.asked_with(
                    project.logged_sends(root / relative, self.name, query))
            export = self.carry_over(opened, self.write_python(opened, types, logged))
            lines.append(f"Wrote {relative}.")
        if original in choices:
            writes = [each for each in self.ordered
                      if each.table == self.original and each.kind in converting.MAKES]
            lines.append(write_file(self.files, original,
                                    _original_text(writes, self.database)))
        table = opened.table(self.name)
        if not isinstance(table, saved_tables.SavedTable) or table._name != self.name:
            refuse(what=f"{relative} doesn't define the Saved table {self.name}.",
                   why="The export needs this table's write().",
                   fix=f"Check the SavedTable call in {relative}, or choose to overwrite "
                   "that file when you convert again.", error=ValueError)
        types[self.name] = _types_told(opened, self.name)
        self.note_guessed_types(types[self.name])
        if writes_python:
            change_lines = [*self.what_changed(_known_types(table)),
                            *self.what_was_carried(root)]
        if hql in choices:
            if export is None:
                export = saved_tables.exported_hive(table)
            text, hivevar_values, _ = export
            lines.append(write_file(self.files, hql, text))
            self.files.keep((root / hql).with_suffix(".hivevars"))
            lines += saved_tables.write_table_hivevars(root / hql, hivevar_values)
        if lines:
            self.files.log_lines.append((self.name, " ".join(lines)))
        return lines + change_lines

    def what_was_carried(self, root: Path) -> list[str]:
        """What became of what you had recorded in the file this one takes the place of."""
        if self.before is None:
            return []
        moved_to = self.files.moved_to(root / table_path(self.name))
        return lines_of(self.name, self.carried, self.before,
                        moved_to.relative_to(root).as_posix())

    def carry_over(self, opened: project.Project, export: tuple[str, dict[str, str], str]
                   ) -> tuple[str, dict[str, str], str]:
        """Copy what you had recorded in the file before, if there was one, into the one just
        written, and give what exported_hive gives of it then."""
        if self.before is None:
            return export
        path = opened.root / table_path(self.name)

        def logic_now() -> LogicToday:
            return logic_today(opened.table(self.name))

        def build(text: str) -> None:
            path.write_text(text, encoding="utf-8", newline="\n")
            saved_tables.forget_written_modules([path])
            saved_tables.exported_hive(opened.table(self.name))

        self.carried = carry_over(
            self.before, path.read_text(encoding="utf-8"), logic_now,
            keeps_newest=self.events.keeps_newest_itself(self.original),
            workbook_decisions=self.workbook_decision_lines or "", builds=build)
        self.opt_outs += self.carried.opt_outs
        if not self.carried.copied:
            return export
        return saved_tables.exported_hive(opened.table(self.name))

    def write_python(self, opened: project.Project, types: dict[str, dict[str, str]],
                     query: Callable[[str], pd.DataFrame] | None
                     ) -> tuple[str, dict[str, str], str]:
        """First infer the columns from the script, then take the preview's exact types. Gives
        what exported_hive gives of the file written."""
        root = opened.root
        pieces = self.events.pieces_of(self.original)
        relative = table_path(self.name)
        if not pieces:
            write_file(self.files, relative, self.create_alone(root))
            return saved_tables.exported_hive(opened.table(self.name))
        first = pieces[0]
        if first.tree is None:
            settings = self.events.settings_before(first)
            self.converted = converting.unread_query(first.text, settings, first.note)
            decisions_text = 'KIND = "rebuilt"\nWRITE = None'
            written = hive_text(table_node(self.name))
            whole = f"INSERT OVERWRITE TABLE {written}\n{first.text}"
            text = self.table_file(self.definition(root, {}, [], ()) + decisions_text,
                                   whole, False, None, first, needs_columns=True)
            write_file(self.files, relative, text)
            return saved_tables.exported_hive(opened.table(self.name))
        types = self.types_by_original_name(types)
        return self.write_query(opened, pieces, types, query)

    def types_by_original_name(self, types: dict[str, dict[str, str]]
                               ) -> dict[str, dict[str, str]]:
        """Each table's types by the name the scripts give it too, as the original's tree
        does. A source read before the scripts write it keeps its own."""
        by_original = {original: types[name] for original, name in self.names.items()
                       if name in types}
        return {**by_original, **types}

    def hive_refuses_it(self, refusal: Exception, pieces: list[BatchStatement]) -> bool:
        """Whether Hive itself refuses the comparison the engine refused. With a type guessed,
        from a workbook's cells or for want of a DESCRIBE, only you can tell."""
        reads = set()
        for piece in pieces:
            reads.update(piece.reads)
        if any(converting.reads_itself(each, self.database) for each in pieces):
            reads.add(self.original)
        return (_HIVE_REFUSES in str(refusal) and self.workbook_decision_lines is None
                and reads.isdisjoint(self.guessed_types))

    def note_guessed_types(self, columns: dict[str, str]) -> None:
        """Note whether a column's type is still a Decision, for which the file gives string."""
        self.guessed_types.discard(self.original)
        if not all(columns.values()):
            self.guessed_types.add(self.original)

    def first_columns(self, pieces: list[BatchStatement],
                      types: dict[str, dict[str, str]],
                      query: Callable[[str], pd.DataFrame] | None
                      ) -> tuple[dict[str, str], list[str]]:
        """The columns the script gives, before there is a Statement to tell their types. A
        query that reads its own table needs them now, so DESCRIBE tells what the script
        doesn't."""
        reads_own = any(converting.reads_itself(each, self.database) for each in pieces)
        return conversion_columns(self.original, self.ordered, converting.read_as_one(pieces),
                                  None, query if reads_own else None, types)

    def asked_with(self, query: Callable[[str], pd.DataFrame]) -> Callable[[str], pd.DataFrame]:
        """`query`, noting the error of the warehouse's it stops with: keeping the statement as
        Hive mends none."""

        def ask(hive: str) -> pd.DataFrame:
            try:
                return query(hive)
            except Exception as error:
                self.warehouse_stopped = error
                raise

        return ask

    def write_query(self, opened: project.Project,
                    pieces: list[BatchStatement], types: dict[str, dict[str, str]],
                    query: Callable[[str], pd.DataFrame] | None, keep_because: str = "",
                    own_words: OwnWords | None = None) -> tuple[str, dict[str, str], str]:
        """Write the table's file from its query. Given `keep_because`, why the engine refused
        the converted query, it is kept as an Unchecked statement, in its script's
        `own_words` where given."""
        root = opened.root
        relative = table_path(self.name)
        first = pieces[0]
        settings = self.events.settings_before(first)
        if len(pieces) > 1:
            # The rows the others add aren't rows the newest version is chosen from.
            self.events.keep_the_history(self.original)
        known_target = converting.known_table(self.ordered, self.original)
        converting.write_stars_by_place(pieces, known_target, types)
        for piece in pieces:
            converting.cut_folded_rows(piece, types)
        hive, own_words, keep_because = self.hive_to_convert(first, own_words, keep_because)
        self.unset_variables = self.events.unset_variables(self.original, hive)
        columns, partitions = self.first_columns(pieces, types, query)
        known = {name: list(fields) for name, fields in types.items()}
        known[self.name] = list(columns)
        target = self.columns_filled(first, columns, partitions)
        self.converted = converting.convert_query(
            settings + hive, known.get, self.database, saved_table=self.name, target=target,
            earlier=self.earlier, keep_because=keep_because,
            own_words=own_words.query if own_words else "")
        if self.converted.kept_whole and self.events.keep_the_history(self.original):
            return self.write_query(opened, pieces, types, query)
        _check_query_inputs(first, self.converted)
        columns = self.columns_in_order(columns, partitions)
        self.note_guessed_types(columns)
        write, decisions_text = self.write_and_decisions(pieces)
        definition = self.definition(root, columns, partitions, ()) + decisions_text
        whole = hive if self.converted.kept_whole else None
        version = first.newest.version if first.newest else None
        text = self.table_file(definition, whole, write == TableWrite.NEW_ROWS,
                               version, first, needs_columns=not columns)
        write_file(self.files, relative, text)
        try:
            return self.finish_export(opened, text, definition, decisions_text, first, types,
                                      query)
        # The engine refuses with an error of any type, by its four-part message; any other
        # stops at Hive it has no way to take.
        except Exception as refusal:  # noqa: BLE001
            because, own_words = "", None
            # A Newest-version write, such as one by a version of text, has its own query, which
            # reads the table's rows, tried first.
            if not self.events.keep_the_history(self.original):
                because, own_words = self.why_to_keep(refusal, pieces)
        # Hive may well take what the Toolbox refuses, so the query stays as it is written.
        path = root / relative
        path.unlink()
        saved_tables.forget_written_modules([path])
        self.opt_outs, self.key = [], []
        return self.write_query(opened, pieces, types, query, because, own_words)

    def hive_to_convert(self, first: BatchStatement, own_words: OwnWords | None,
                        keep_because: str) -> tuple[str, OwnWords | None, str]:
        """The write's Hive, its tables named as in dev, with what write_query was given of it:
        for a write sqlglot reads and can't write again, the script's `own_words`, and why
        they are kept."""
        if own_words is None:
            try:
                hive = self.events.write_of_pieces(self.original, self.names)
                return hive, None, keep_because
            except converting.CantBeWritten as why:
                own_words = self.events.write_in_own_words(self.original, self.names)
                if own_words is None:
                    raise _CantBeKept(first, why) from why
                keep_because = str(why)
        return own_words.insert, own_words, keep_because

    def why_to_keep(self, refusal: Exception, pieces: list[BatchStatement]
                    ) -> tuple[str, OwnWords | None]:
        """Why a query the Toolbox stopped at stays as Hive, and the script's own words for it,
        where it wasn't one of the engine's refusals that stopped it."""
        self.refuse_what_hive_would(refusal, pieces)
        if _WHAT_HAPPENED in str(refusal):
            return one_line_message(refusal), None
        return (one_line_message(refusal),
                self.events.write_in_own_words(self.original, self.names))

    def write_and_decisions(self, pieces: list[BatchStatement]
                            ) -> tuple[TableWrite | None, str]:
        """The write convert proposes for the table, and the lines of its file that give its
        kind, that write and the workbook's Decisions."""
        kind, reason = self.events.proposed_kind(self.original)
        write, why = self.events.proposed_write(self.original)
        text = _kind_and_write(kind, reason, write, why,
                               self.events.keeps_newest_itself(self.original))
        if self.workbook_decision_lines is not None:
            return write, text + self.workbook_decision_lines
        return write, text + _pivot_filter_lines(pieces, self.name)

    def refuse_what_hive_would(self, refusal: Exception, pieces: list[BatchStatement]) -> None:
        """Raise the engine's refusal of a query again where keeping it as an Unchecked
        statement wouldn't help: it is one already, the warehouse stopped, or Hive refuses the
        query too."""
        if refusal is self.warehouse_stopped:
            raise refusal
        if self.converted.kept_whole:
            if _WHAT_HAPPENED in str(refusal):
                raise refusal
            raise _CantBeKept(pieces[0], refusal) from refusal
        if self.hive_refuses_it(refusal, pieces):
            raise _HiveRefusesIt(pieces[0], refusal) from refusal

    def columns_filled(self, first: BatchStatement, columns: dict[str, str],
                       partitions: list[str]) -> list[str] | None:
        """The table's columns its query fills by place, where a CREATE or DESCRIBE names
        them."""
        if (converting.create_of(self.ordered, self.original) is None
                and first.described is None):
            return None
        return target_columns(
            columns, partitions, first,
            one_partition=self.events.fills_one_partition(self.original))

    def columns_in_order(self, columns: dict[str, str], partitions: list[str]
                         ) -> dict[str, str]:
        """A SELECT with unnamed items can give more columns than its list of named
        items. Keep all their places and ask about each type the Hive reader missed."""
        if not self.converted.output_order:
            return columns
        names = [*self.converted.output_order, *partitions]
        return {name: columns.get(name, "") for name in names}

    def table_file(self, definition: str, whole: str | None, only_new_rows: bool,
                   version: str | None, first: BatchStatement, *,
                   needs_columns: bool) -> str:
        """The table's editable logic, with the Decisions its query needs."""
        short = split_table_name(self.name)[1]
        converted = self.converted
        opened = project.Project(self.files.root)
        converted.table_imports = [_import_by_its_file(opened, line)
                                   for line in converted.table_imports]
        imports = set(converted.names)
        if converted.tag_is_quoted:
            imports.update({"run_value", "script_tag_answers", "tag_text", "TAGS"})
        if converted.kept_whole:
            imports.add("REVIEWED")
        if needs_columns:
            imports.update({"COLUMNS", "check_columns"})
        _check_generated_name(self.original, self.name, imports)
        definition += _review_and_tags(converted, short, first.where())
        logic = converting.saved_table_logic(
            converted.logic(), self.name, short, converted.write,
            converted.static_partition, whole, only_new_rows, version, definition=definition,
            script_tags=converted.tag_is_quoted, needs_columns=needs_columns)
        # A query alone writes no table of its own, so it is named for its script.
        origin = self.original
        if first.kind == converting.QUERY or self.workbook_decision_lines is not None:
            origin = first.script
        return converted_from_line(self.name, origin) + "\n\n" + logic

    def finish_export(self, opened: project.Project, text: str, definition: str,
                      decisions_text: str, first: BatchStatement,
                      types: dict[str, dict[str, str]],
                      query: Callable[[str], pd.DataFrame] | None
                      ) -> tuple[str, dict[str, str], str]:
        """Build the actual file's preview and export. Mark each opt-out the logic needs."""
        root = opened.root
        path = root / table_path(self.name)
        write, _ = self.events.proposed_write(self.original)
        checked_columns = False
        for _ in range(MOST_OPT_OUTS):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", UserWarning)
                    table = opened.table(self.name)
                    if checked_columns:
                        return saved_tables.exported_hive(table)
                    preview = table._logic.preview()
                    to_hive(preview)
                    pieces = self.events.pieces_of(self.original)
                    # A CREATE ... AS alone gives its table's types, not the INSERTs after it.
                    stacked_on = len(pieces) > 1 and pieces[0].kind == converting.CREATE_AS
                    columns, partitions = conversion_columns(
                        self.original, self.ordered, converting.read_as_one(pieces),
                        None if stacked_on else preview, query, types)
                    columns = self.columns_in_order(columns, partitions)
                    self.note_guessed_types(columns)
                    keys = proposed_keys_of_write(
                        preview, partitions, list(columns), write, first.newest)
                    final = self.definition(root, columns, partitions, keys) + decisions_text
                    checked_columns = True
                    self.key = keys[0] if keys else []
                    if definition == final:
                        continue
                    text = text.replace(definition, final, 1)
            # The engine's refusals are of several types. One with no opt-out to add goes on.
            except Exception as refusal:
                changed = converting.with_opt_out(text, str(refusal))
                if changed is None:
                    raise
                text, added = changed
                self.opt_outs.append(added)
            path.write_text(text, encoding="utf-8", newline="\n")
            saved_tables.forget_written_modules([path])
        refuse(what=f"convert couldn't build the write of {self.name}.",
               why=f"Its query needed more than {MOST_OPT_OUTS} opt-outs.",
               fix=f"Split the query at {first.where()} into steps and convert again.",
               error=ValueError)

    def definition(self, root: Path, columns: dict[str, str], partitions: list[str],
                   keys: tuple[list[str], ...]) -> str:
        """The Saved table in Dev's own folder, even if the original gave a LOCATION."""
        _, short = split_table_name(self.name)
        # DEV's name as admin/databases.py writes it, capitals and all.
        folder = location_root(root, database_name(root, "DEV"))
        if not folder:
            refuse(what=f"convert couldn't choose a location for {self.name}.",
                   why="An external table needs a folder in the Dev Database for its data.",
                   fix="Fill in DEV's location_root in admin/databases.py, then convert again.",
                   error=ValueError)
        if not columns and not self.converted.kept_whole:
            refuse(what=f"convert couldn't find column names for {self.original}.",
                   why="The Saved table needs a name for each column it writes.",
                   fix="List the columns in CREATE TABLE or name each SELECT item with AS.",
                   error=ValueError)
        location = location_under(folder, self.name)
        stored_as = self.stored_as()
        decisions_text, fields = _conversion_fields(columns, self.converted)
        lines = [*decisions_text, f"{short} = SavedTable(",
                 f"    {escaped_literal(self.name)},", *fields]
        if partitions:
            lines.append(f"    partitioned_by=[{', '.join(self.names_read(partitions))}],")
        if keys:
            lines.append(f"    key=[{', '.join(self.names_read(keys[0]))}],")
        lines.append(f'    stored_as={escaped_literal(stored_as)},  '
                     '# "ORC" or "PARQUET": choose before create()')
        lines.append(f"    location={escaped_literal(location)},")
        properties = {name: value for name, (value, _)
                      in self.events.properties_set(self.original).items()
                      if not _why_not_a_property(name, value, stored_as)}
        if properties:
            lines.append(f"    properties={dict_as_python(properties)},")
        return "\n".join([*lines, ")", "", ""])

    def names_read(self, columns: list[str]) -> list[str]:
        """Each column's name as the file's code gives it: a Decision's, where one names it."""
        return [self.converted.output_names.get(column, escaped_literal(column))
                for column in columns]

    def create_alone(self, root: Path) -> str:
        """A CREATE with no INSERT has just one step and no rows to preview."""
        create = converting.create_of(self.ordered, self.original)
        columns, partitions = converting.created_columns(create)
        short = split_table_name(self.name)[1]
        return (f'"""{self.name}, created empty."""\n\n'
                "from sqlglot_composer import SavedTable, Statement, create_table\n\n"
                + self.definition(root, columns, partitions, ())
                + 'KIND = "rebuilt"\nWRITE = None\n\n\n'
                "def write() -> Statement:\n"
                f"    return create_table({short}, may_exist=True)\n")


def dict_as_python(values: dict[str, str]) -> str:
    """A dict of text written as Python on one line, as a Table reference writes text."""
    pairs = [f"{escaped_literal(name)}: {escaped_literal(value)}"
             for name, value in values.items()]
    return f"{{{', '.join(pairs)}}}"


def _why_not_a_property(name: str, value: str, stored_as: str) -> str:
    """Why a table property a script sets has no place in a Saved table's properties=, or the
    argument to write in its place, as a sentence goes on; or "" where it has one."""
    purge = f"purge={value.capitalize()}"
    if value.lower() not in ("true", "false"):
        purge = "purge=True or purge=False"
    compression_property, compressions = FILE_FORMATS[stored_as]
    compression = f"compression={python_literal(value.upper())}"
    if value.upper() not in compressions:
        choices = in_words([python_literal(choice) for choice in compressions], "or")
        compression = f"compression= and one of {choices}"
    to_set_it = ". To set it, add {} to its SavedTable(...)"
    by_name = {
        "external": ", as create() always makes an external table",
        "transactional": ", as a Saved table is external, and Hive keeps that for its own "
                         "tables",
        PURGE: to_set_it.format(purge),
        compression_property.lower(): to_set_it.format(compression),
    }
    return by_name.get(name.lower(), "")


def converted_from_line(name: str, origin: str) -> str:
    """The first line of a converted table's file: what it was converted from."""
    return escaped_literal(f"{name}, converted from {origin}.")


def _conversion_fields(columns: dict[str, str], converted: converting.ConvertedQuery
                       ) -> tuple[list[str], list[str]]:
    """Decision lines for unknown names and types and the columns that read them."""
    if not columns:
        marker = escaped_literal(saved_tables.PENDING_COLUMN)
        return ([f"COLUMNS = None  {project.OPEN_DECISION} Give each output a name and Hive "
                 'type in SELECT order, such as {"job_id": "bigint", "minutes": "int"}. '
                 'Until then export() shows only preview().', ""],
                ["    # This marker keeps the file importable. It is never written to Hive.",
                 f"    columns=COLUMNS or {{{marker}: None}},"])
    pending = []
    fields = ["    columns={"]
    name_decisions = _name_decisions_read(columns, converted)
    if name_decisions:
        pending.append("# For NAME, count only unnamed SELECT items, including those in WITH.")
        pending.append("# For TYPE, count every column in the Saved table, in order.")
    for proposed in name_decisions:
        pending.append(f"{proposed.decision} = None  {project.OPEN_DECISION} Name the "
                       f"column for {escaped_literal(proposed.expression)}. Replace None with "
                       f"{escaped_literal(proposed.name)} or your own name.")
    for number, (column, kind) in enumerate(columns.items(), start=1):
        name = escaped_literal(column)
        if kind:
            value = escaped_literal(kind)
        else:
            answer = f"COLUMN_{number}_TYPE"
            pending.append(f"{answer} = None  {project.OPEN_DECISION} Hive type for {name}. "
                           'Replace None with its type, such as "bigint". Until then the '
                           'table uses "string".')
            value = f'{answer} or "string"'
        field_name = converted.output_names.get(column, name)
        fields.append(f"        {field_name}: {value},")
    if pending:
        pending.append("")
    return pending, [*fields, "    },"]


def _name_decisions_read(columns: dict[str, str], converted: converting.ConvertedQuery
                         ) -> list[converting.NamedColumn]:
    """The Decisions on a column's name the file reads. In a query kept whole as Hive only the
    table's columns can read one, and none does where a CREATE TABLE names them."""
    if not converted.kept_whole:
        return converted.name_decisions
    read = set()
    for column in columns:
        decision, _, _ = converted.output_names.get(column, "").partition(" or ")
        read.add(decision)
    return [each for each in converted.name_decisions if each.decision in read]


def _open_write_line(keeps_newest: bool) -> str:
    """The comment of a WRITE line convert leaves open: write() does what the script does, and
    only its name is asked for."""
    choices = in_words([python_literal(choice) for choice in TableWrite], "or")
    does, asked = "writes the whole table again", f"the nearest of {choices}"
    if keeps_newest:
        does = "keeps the newest row of each Key"
        asked = python_literal(TableWrite.NEWEST_VERSION)
    return (f"{project.OPEN_DECISION} write() {does}, as your script does, so leave write() as "
            f"it is. WRITE only names what it does. Replace None with {asked}.")


def _kind_and_write(kind: TableKind | None, reason: str, write: TableWrite | None, why: str,
                    keeps_newest: bool) -> str:
    """The proposals for the table's Decision lines."""
    reason = " ".join(reason.splitlines())
    why = " ".join(why.splitlines())
    kind_note = f"# {reason}"
    if kind is None:
        kind_note = project.open_kind_note(reason)
    write_note = ""
    if kind == TableKind.HISTORY and write is None:
        write_note = f"  {_open_write_line(keeps_newest)}"
    elif why:
        write_note = f"  # {why}"
    return (f"KIND = {python_literal(kind)}  {kind_note}\n"
            f"WRITE = {python_literal(write)}{write_note}")
