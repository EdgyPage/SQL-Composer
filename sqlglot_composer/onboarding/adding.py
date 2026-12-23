"""Add one table to a Project from the warehouse or the Project's own Template."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from .. import project_9, tables_9
from ..core import describe
from ..core.refusals import need_warehouse_call, refuse
from ..core.shared import counted, escaped_literal, python_literal, split_table_name
from .files import (
    archive_replaced, files_answered_overwrite, files_to_write, project_file, project_folder,
    put_back_written_files, record_lineage, table_path, write_file,
)


def add_table(name: str, query: Callable[[str], pd.DataFrame] | None = None, *,
              overwrite: dict[str, str] | None = None) -> None:
    """Create a table's Python file. Run add_table in your Project folder or in admin/.

    For a source you read from the warehouse, pass your query function itself. It takes
    Hive text and returns a pandas DataFrame. For example, add_table("ops.job_events", query)
    uses DESCRIBE to write the columns and types to tables/ops/job_events.py. A Partition
    is a slice of rows, such as one day's events. For a partitioned table, add_table prints
    how many Partitions the warehouse lists with SHOW PARTITIONS.

    For a Saved table you write yourself, leave out query. For example, add_table("mart_dev.x")
    creates tables/mart_dev/x.py from admin/templates/saved_table.py. The call prints open
    Decision lines such as KIND. Also fill in every <...> in the file, including the source
    imports, columns and types, location and the logic in preview() and write().

    If the file exists, the call stops. The printed OVERWRITE dictionary selects "overwrite",
    which moves the old file to admin/removed/ and writes a new one. To leave the file alone,
    change "overwrite" to "keep" before you run the call again with overwrite=OVERWRITE.
    """
    name = project_9.in_small_letters(name)
    arguments = python_literal(name)
    if query is not None:
        arguments += ", query"
    call = f"add_table({arguments})"
    root = project_folder(call)
    relative = table_path(name)
    choices = files_to_write(root, [relative], overwrite, call)
    path = root / relative
    if not choices:
        decisions = project_9.open_decision_lines(path, relative)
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
            text, lines = source_from_warehouse(name, path, query, call)
        written = archive_replaced(files, files_answered_overwrite(choices))
        written.append(write_file(files, relative, text))
        files.log_lines.append((name, " ".join(written)))
        decisions = project_9.open_decision_lines(path, relative)
        lineage = record_lineage(files, f"{relative} add_table()")
    print("\n".join([*written, *lines, *decisions, *lineage]))


def _saved_table_text(root: Path, name: str) -> str:
    """The user's Template with just this table and its Database filled in."""
    template = project_file(root, "admin/templates/saved_table.py")
    if not template.is_file():
        refuse(what="The Project has no admin/templates/saved_table.py.",
               why="This Template gives each new Saved table its file.",
               fix="Run project_9.start() in the Project's top folder to add what's missing.",
               error=FileNotFoundError)
    database, table = split_table_name(name)
    text = template.read_text(encoding="utf-8")
    if table in project_9.template_names(text):
        refuse(what=f"The Saved table {name} would use the name {table} twice.",
               why=f"Your Template already uses {table}. Python needs a separate name "
               "for the Saved table.",
               fix="Choose another table name, such as mart_dev.job_days.",
               error=ValueError)
    return text.replace("<DB>", database).replace("<TABLE>", table)


def source_from_warehouse(name: str, path: Path, query: Callable[[str], pd.DataFrame] | None,
                          call: str) -> tuple[str, list[str]]:
    """The source's file and what to print about the Partitions the warehouse lists."""
    need_warehouse_call(call, "query", query, "It reads the columns with DESCRIBE.")
    logged_query = project_9.logged_sends(path, name, query)
    source = describe.describe_table(name, logged_query, call)
    if not source.columns:
        refuse(what=f"DESCRIBE {name} listed no columns.",
               why="A source's file needs its columns and their types.",
               fix="Check the name and that query returns the columns DESCRIBE lists.",
               error=ValueError)
    # Check the Table reference before writing a file that the Project will import.
    tables_9.Table(name, columns=source.columns, partitioned_by=source.partitioned_by,
                   descriptions=source.descriptions)
    lines = []
    if source.partitioned_by:
        listed = describe.printed_answer(logged_query, f"SHOW PARTITIONS {name}", call)
        lines.append(f"SHOW PARTITIONS listed {counted(len(listed), 'Partition')}.")
    return source_text(source), lines


def source_text(source: describe.Description) -> str:
    """A source is just its Table reference. Keep the warehouse's column order and comments."""
    _, table = split_table_name(source.name)
    lines = [f'"""{source.name}"""', "", "from sqlglot_composer.tables_9 import Table", "",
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
