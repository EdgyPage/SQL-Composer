"""Add one table to a Project from the warehouse or the Project's own Template."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from .. import project, saved_tables
from ..core import describe
from ..core.refusals import need_warehouse_call, refuse
from ..sql_builder.core.shared import (
    counted, escaped_literal, in_words, python_literal, split_table_name,
)
from ..core.tables import TABLE_NAME
from ..decision_types import location_under
from ..project_databases import database_name, file_format_of, location_root
from ..project_files import (is_importable, python_text, view_to_make,
                             without_encoding_comment)
from .files import (
    archive_replaced, files_answered_overwrite, files_to_write, project_file, project_folder,
    put_back_written_files, record_lineage, table_path, write_file,
)


def add_table(name: str, query: Callable[[str], pd.DataFrame] | None = None, *,
              overwrite: dict[str, str] | None = None) -> None:
    """Create a table's Python file. Run add_table in your Project folder or in admin/.

    For a source you read from the warehouse, pass your query function itself. It takes
    Hive text and returns a pandas DataFrame. For example, add_table("ops.job_events", query)
    uses DESCRIBE to write the columns and types to tables/ops/job_events.py. If Python can't
    import the table by its name, such as raw.global, add a view of it instead. A Partition
    is a slice of rows, such as one day's events. For a partitioned table, add_table prints
    how many Partitions the warehouse lists with SHOW PARTITIONS. It also prints which column
    looks like the Key by its name, or that none does.

    For a Saved table you write yourself, leave out query. For example, add_table("mart_dev.x")
    creates tables/mart_dev/x.py from admin/templates/saved_table.py. The call prints open
    Decision lines such as KIND. Also fill in every <...> in the file, including the source
    imports, columns and types, location and the logic in preview() and write().

    If the file exists, the call stops. The printed OVERWRITE dictionary selects "overwrite",
    which moves the old file to admin/removed/ and writes a new one. To leave the file alone,
    change "overwrite" to "keep" before you run the call again with overwrite=OVERWRITE.
    """
    name = project.in_small_letters(name)
    arguments = python_literal(name)
    if query is not None:
        arguments += ", query"
    call = f"add_table({arguments})"
    root = project_folder(call)
    if query is not None:
        check_sources_import([name], "add the view in the table's place")
    relative = table_path(name)
    choices = files_to_write(root, [relative], overwrite, call)
    path = root / relative
    if not choices:
        decisions = project.open_decision_lines(path, relative)
        print("\n".join([f"Kept {relative}.", *decisions]))
        return
    with put_back_written_files(root, "add_table", name) as files:
        if query is None:
            text = _saved_table_text(root, name)
            lines = [
                f"Open {relative}. Answer the printed Decision lines and fill in every <...>.",
                "Check the source imports, columns and types, location, preview() and write().",
                "Until you fill in the blanks, Python may report invalid syntax.",
                "Save the file. In admin/workbench.ipynb, run the first code cell to set up "
                "project, then run print(project.check()).",
                f"After fixing any issues, run project.table({arguments}).export() to write "
                "the .hql file and record the table's columns in the Lineage state.",
            ]
        else:
            source, lines = source_from_warehouse(name, path, query, call)
            text = source_text(source)
            lines.append(_key_by_name_line(source, relative))
        written = archive_replaced(files, files_answered_overwrite(choices))
        written.append(write_file(files, relative, text))
        files.log_lines.append((name, " ".join(written)))
        decisions = project.open_decision_lines(path, relative)
        lineage = record_lineage(files, f"{relative} add_table()")
    print("\n".join([*written, *lines, *decisions, *lineage]))


def check_sources_import(names: list[str], next_step: str) -> None:
    """Refuse a source Python can't import by its name, naming each. Someone else's table keeps
    its name, so the way is a view of it with another; `next_step` says what to do with it."""
    refused = [name for name in names if isinstance(name, str) and TABLE_NAME.fullmatch(name)
               and not is_importable(name)]
    if not refused:
        return
    views = [view_to_make(name)[1] for name in refused]
    refuse(what=f"Python can't import a table named {in_words(refused, 'or')}.",
           why="Each source has a file in tables/, imported by the table's own name, and a "
           "name in Python can't start with a digit or be one of its own words, such as "
           "global.",
           fix="Make a view of it with another name, in a Database you can write to, and "
           f"{next_step}:\n    " + "\n    ".join(views), error=ValueError)


def _saved_table_text(root: Path, name: str) -> str:
    """The user's Template with just this table and its Database filled in."""
    template = project_file(root, "admin/templates/saved_table.py")
    if not template.is_file():
        refuse(what="The Project has no admin/templates/saved_table.py.",
               why="This Template gives each new Saved table its file.",
               fix="Run Project.start() in the Project's top folder to add what's missing.",
               error=FileNotFoundError)
    database, table = split_table_name(name)
    text = without_encoding_comment(python_text(template))
    if table in project.template_names(text):
        refuse(what=f"The Saved table {name} would use the name {table} twice.",
               why=f"Your Template already uses {table}. Python needs a separate name "
               "for the Saved table.",
               fix="Choose another table name, such as mart_dev.job_days.",
               error=ValueError)
    # Its name as admin/databases.py writes it, capitals and all.
    dev = database_name(root, "DEV")
    folder = location_root(root, dev)
    if folder and project.in_small_letters(dev) == database:
        text = text.replace('"<LOCATION>"', escaped_literal(location_under(folder, name)))
    # A Template you wrote may lack it.
    text = project.with_stored_as(
        text, 'stored_as="<STORED_AS>",  # "ORC" or "PARQUET": choose before create()')
    text = text.replace("<STORED_AS>", file_format_of(root, database))
    return text.replace("<DB>", database).replace("<TABLE>", table)


def _key_by_name_line(source: describe.Description, relative: str) -> str:
    """The line saying which column looks like a source's Key by its name alone: `id`, or the
    table's own name with _id, as alert_id in ops.run_alerts. It reads no rows."""
    _, table = split_table_name(source.name)
    singular = re.sub("s$", "", re.sub("ies$", "y", table.lower()))
    own_ids = ("id", f"{singular}_id", f"{singular.rpartition('_')[2]}_id")
    for column in source.columns:
        if column.lower() in own_ids:
            return (f"{source.name}: {column} looks like its Key, by its name. If each row has "
                    f"its own {column}, add key=[{escaped_literal(column)}] in {relative}.")
    return (f"{source.name}: no column looks like its Key, by its name. If you know which "
            f"columns tell its rows apart, add them as key=[...] in {relative}.")


def source_from_warehouse(name: str, path: Path, query: Callable[[str], pd.DataFrame] | None,
                          call: str) -> tuple[describe.Description, list[str]]:
    """The source as DESCRIBE gives it, and what to print of the Partitions the warehouse
    lists."""
    need_warehouse_call(call, "query", query, "It reads the columns with DESCRIBE.")
    logged_query = project.logged_sends(path, name, query)
    source = describe.describe_table(name, logged_query, call)
    if not source.columns:
        refuse(what=f"DESCRIBE {name} listed no columns.",
               why="A source's file needs its columns and their types.",
               fix="Check the name and that query returns the columns DESCRIBE lists.",
               error=ValueError)
    # Check the Table reference before writing a file that the Project will import.
    saved_tables.Table(name, columns=source.columns, partitioned_by=source.partitioned_by,
                   descriptions=source.descriptions)
    lines = []
    if source.partitioned_by:
        hive = describe.show_partitions(name)
        listed = describe.printed_answer(logged_query, hive, call)
        lines.append(f"SHOW PARTITIONS listed {counted(len(listed), 'Partition')}.")
    return source, lines


def source_text(source: describe.Description) -> str:
    """A source is just its Table reference. Keep the warehouse's column order and comments."""
    _, table = split_table_name(source.name)
    lines = [f'"""{source.name}"""', "", "from sqlglot_composer import Table", "",
             f"{table} = Table(", f"    {escaped_literal(source.name)},"]
    fields = (("columns", source.columns), ("descriptions", source.descriptions))
    for argument, values in fields:
        if values:
            lines.append(f"    {argument}={{")
            for column, value in values.items():
                lines.append(f"        {escaped_literal(column)}: {escaped_literal(value)},")
            lines.append("    },")
    if source.partitioned_by:
        lines.append(f"    partitioned_by={escaped_literal(source.partitioned_by)},")
    return "\n".join([*lines, ")", ""])
