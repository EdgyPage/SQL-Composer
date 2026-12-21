"""Turn Hive scripts into Saved tables, in the order their queries read one another."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .. import converting, decisions, project, project_9, tables_9, workflows
from ..converting import BatchStatement
from ..core.describe import Description
from ..core.refusals import GuardRefused, LoadRefused, refuse
from ..core.shared import escaped_literal, in_words, python_literal, split_table_name
from ..lineage import export_table_drawing, record_lineage_state
from ..project_files import put_back_if_refused
from ..running import to_hive
from .adding import source_from_warehouse, source_text
from .files import (
    archive_replaced, files_to_write, project_file, project_folder, table_path, write_file,
)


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

    Each .original.hql holds just that table's original statements. If a script makes a
    temporary Staging table for its Final query, convert can put its query in WITH instead
    of making a separate table file. That WITH goes in the Final query's .original.hql too.
    To keep a Staging table as its own file, pass staging={"ops.stage": "keep"}.
    The .drawing.json beside each .py holds the steps and arrows for admin/builder.html.

    If a file exists, convert stops before writing. Copy the printed OVERWRITE dictionary,
    change "overwrite" to "keep" for each file to leave alone and run again with
    overwrite=OVERWRITE. Keeping slow.py and replacing slow.hql exports your edits from
    slow.py. Each replaced file goes to admin/removed/.

    Review the logic and answer the Decision lines in the .py. For a History table, WRITE
    records how rows are added. "append" adds every row, "replace_partition" replaces the
    Partitions those rows belong to, "new_rows" adds only missing rows and "newest_version"
    keeps the highest version per Key and Partition. Edit write() to match your choice.

    After saving, start a fresh session in admin/workbench.ipynb and run its first cell.
    Run print(project.check()) to find open Decisions and older exports. For the example above,
    set table = project.table("mart_dev.slow") and run table.export() to refresh slow.hql.
    Run table.lineage() and open the HTML path it returns to see the drawing.
    """
    call = f"convert({python_literal(name)}, ...)"
    root = project_folder(call)
    dev = project.dev_database(root, call)
    table_path(f"{dev}.{name}")
    scripts = _conversion_scripts(call, hive, file, files)
    try:
        statements = converting.batch_statements(scripts, database, f"{database}.{name}")
        project.fold_staging_tables(call, statements, staging or {}, database, for_batch=False)
        check_conversion_statements(statements)
        names, ordered = project.conversion_plan(call, statements, dev, rename or {},
                                                 for_batch=False)
        save_conversion(root, ordered, names, database, query, overwrite, call)
    except converting.ConversionRefused as why:
        refuse(what=f"{call} couldn't read the Hive as a table's query or write.",
               why=f"{why}.",
               fix="Check that statement in a copy of the script, then convert the copy.",
               error=ValueError)


def _conversion_scripts(call: str, hive: str | None, file: str | None,
                        files: str | list[str] | None) -> list[tuple[str, str]]:
    """The scripts as (name, Hive), read in the notebook's folder."""
    if files is None or files == [] and (hive is not None or file is not None):
        text = project.hive_given(call, hive, file)
        return [(Path(file).name if file else "given.hql", text)]
    if hive is not None or file is not None:
        refuse(what=f"{call} got files= as well as another script.",
               why="files= already names every script to read.",
               fix="Give Hive text, file= or files= on its own.", error=ValueError)
    if files == []:
        files = project.scripts_beside_the_notebook(call, for_batch=False)
    return project.scripts_given(call, files, for_batch=False)


def check_conversion_statements(statements: list[BatchStatement]) -> None:
    """Report an unreadable statement before writing anything."""
    for each in statements:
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
    """The four files of a converted table, in the same order for checking and writing."""
    path = Path(table_path(name))
    return [path.with_suffix(end).as_posix()
            for end in (".py", ".hql", ".original.hql", ".drawing.json")]


def save_conversion(root: Path, ordered: list[BatchStatement], names: dict[str, str],
                    database: str, query: Callable[[str], pd.DataFrame] | None,
                    overwrite: dict[str, str] | None, call: str, *,
                    samples: dict[str, dict[str, str]] | None = None,
                    workbook_decisions: dict[str, str] | None = None) -> None:
    """Check all paths together. A failure on the last table puts back even the first."""
    workbook_decisions = workbook_decisions or {}
    sources = converting.tables_read_as_they_were(ordered, names)
    paths = []
    for original, name in names.items():
        _check_generated_name(original, name)
        paths.extend(_table_paths(name))
    for source in sources:
        relative = table_path(source)
        if source in names.values():
            refuse(what=f"convert would save a table as {source}, also a source.",
                   why="The two tables need different files.",
                   fix="Use rename= to give the Saved table another name.", error=ValueError)
        if not project_file(root, relative).is_file():
            paths.append(relative)
    choices = files_to_write(root, paths, overwrite, call)
    lines = [f"Kept {path}." for path in paths if path not in choices]
    if choices:
        opened = project_9.Project(root)
        modules = [root / path for path in choices if path.endswith(".py")]
        try:
            with put_back_if_refused(root):
                imported = [table_path(name) for name in [*sources, *names.values()]]
                tables_9.forget_written_modules(root / path for path in imported)
                lines += archive_replaced(root, choices)
                types = _add_conversion_sources(opened, sources, query, call, lines,
                                                samples or {})
                for original in converting.tables_in_order(ordered):
                    workbook_decision_lines = workbook_decisions.get(names[original])
                    table = _ConversionTable(original, ordered, names, database,
                                             workbook_decision_lines)
                    lines += table.save(opened, choices, types, query)
                lines += record_lineage_state(root, call)
        except BaseException:
            # A file imported to build an export may since have been put back.
            tables_9.forget_written_modules(modules)
            raise
    print("\n".join(lines + _conversion_decisions(root, list(names.values()))))


def _conversion_decisions(root: Path, names: list[str]) -> list[str]:
    """Show where to answer open Decisions and how to refresh each affected export."""
    lines = []
    waiting = []
    for name in names:
        relative = table_path(name)
        pending = project_9.open_decision_lines(root / relative, relative)
        if pending:
            lines += pending
            waiting.append(name)
    if waiting:
        lines.append("Save your answers and start a fresh session in admin/workbench.ipynb. "
                     "Run its first code cell, then print(project.check()).")
        lines.append("To replace each .hql with the Hive from its edited .py, run the "
                     "matching call below.")
        for name in waiting:
            lines.append(f"project.table({python_literal(name)}).export()")
    return lines


def _add_conversion_sources(opened: project_9.Project, sources: list[str],
                            query: Callable[[str], pd.DataFrame] | None,
                            call: str, lines: list[str],
                            samples: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """Use existing sources as they are, adding only those absent from the Project."""
    types = {}
    for name in sources:
        relative = table_path(name)
        path = opened.root / relative
        if not path.is_file():
            if query is None and name in samples:
                text = source_text(Description(name, samples[name]))
                notes = [f"Check the types in {relative}. The workbook's cells suggested them."]
            else:
                text, notes = source_from_warehouse(name, path, query, call)
            written = write_file(opened.root, relative, text)
            lines += [written, *notes]
            project_9.log_action(opened.root, "convert", name, written)
        types[name] = _known_types(opened.table(name))
    return types


def _check_query_inputs(first: BatchStatement, converted: converting.ConvertedQuery) -> None:
    """Name the source or Script tag still needed to build this query."""
    if converted.missing:
        missing = in_words(converted.missing)
        refuse(what=f"{first.where()} needs a Table reference for {missing}.",
               why="convert needs the columns of every source this query reads.",
               fix="Check the source names. Add a missing source with "
               f"add_table({python_literal(converted.missing[0])}, query), then convert again.",
               error=ValueError)
    if converted.tag_is_quoted:
        tags = [f'<PARM="{name}"/>' for name in converted.tag_is_quoted]
        refuse(what=f"{first.where()} still has a Script tag.",
               why=f"convert needs a value for {in_words(tags)} to build the query.",
               fix="In a copy of the script, replace each Script tag with its value, then "
               "convert the copy.", error=ValueError)


def _known_types(table: tables_9.Table) -> dict[str, str]:
    """The types the Hive reader knows from this Table reference."""
    return {name: kind or "" for name, kind in table._columns.items()}


@dataclass
class _ConversionTable:
    """One original table and the statements that make it in Dev."""

    original: str
    ordered: list[BatchStatement]
    names: dict[str, str]
    database: str
    workbook_decision_lines: str | None

    @property
    def name(self) -> str:
        return self.names[self.original]

    def save(self, opened: project_9.Project, choices: dict[str, str],
             types: dict[str, dict[str, str]], query: Callable[[str], pd.DataFrame] | None
             ) -> list[str]:
        """Build from the newly written or kept .py, so its .hql matches export()."""
        relative, hql, original, drawing = _table_paths(self.name)
        root = opened.root
        lines = []
        export = None
        if relative in choices:
            logged = None
            if query is not None:
                logged = project_9.logged_sends(root / relative, self.name, query)
            export = self.write_python(opened, types, logged)
            lines.append(f"Wrote {relative}.")
        if original in choices:
            writes = [converting.original_hive(each, self.database) for each in self.ordered
                      if each.table == self.original and each.kind in converting.MAKES]
            lines.append(write_file(root, original, ";\n".join(writes) + ";\n"))
        table = opened.table(self.name)
        if not isinstance(table, tables_9.SavedTable) or table._name != self.name:
            refuse(what=f"{relative} doesn't define the Saved table {self.name}.",
                   why="The export and drawing need this table's write().",
                   fix=f"Check the SavedTable call in {relative}, or choose to overwrite "
                   "that file when you convert again.", error=ValueError)
        types[self.name] = _known_types(table)
        if hql in choices:
            if export is None:
                export, _, _ = tables_9.exported_hive(table)
            lines.append(write_file(root, hql, export))
        if drawing in choices:
            export_table_drawing(root, self.name)
            lines.append(f"Wrote {drawing}.")
        if lines:
            project_9.log_action(root, "convert", self.name, " ".join(lines))
        return lines

    def write_python(self, opened: project_9.Project, types: dict[str, dict[str, str]],
                     query: Callable[[str], pd.DataFrame] | None) -> str:
        """First infer the columns from the script, then take the preview's exact types."""
        root = opened.root
        order = converting.without_next_run_writes(self.ordered, self.original)
        pieces = converting.pieces_of(converting.writes_to(order, self.original))
        relative = table_path(self.name)
        if not pieces:
            write_file(root, relative, self.create_alone(root))
            return tables_9.exported_hive(opened.table(self.name))[0]
        first = pieces[0]
        hive = converting.write_of_pieces(self.original, pieces, order, self.names,
                                          self.database)
        settings = converting.settings_before(first, order)
        columns, partitions = project.conversion_columns(
            root, self.original, order, first, None, None, types)
        known = {name: list(fields) for name, fields in types.items()}
        known[self.name] = list(columns)
        converted = converting.convert_query(settings + hive, known.get, self.database,
                                              saved_table=self.name)
        _check_generated_name(self.original, self.name, converted.names)
        _check_query_inputs(first, converted)
        kind, reason = converting.proposed_table_kind(order, self.original, self.database)
        write, why = converting.proposed_write_of(order, first, self.database)
        decisions_text = _kind_and_write(kind, reason, write, why)
        origin = self.original
        if self.workbook_decision_lines is not None:
            origin = first.script
            decisions_text += self.workbook_decision_lines
        definition = self.definition(root, columns, partitions, ()) + decisions_text
        short = split_table_name(self.name)[1]
        whole = hive if converted.kept_whole else None
        version = first.newest.version if first.newest else None
        logic = converting.saved_table_logic(
            converted.logic(table_file=True), self.name, short, converted.write,
            converted.static_partition, whole, write == decisions.TableWrite.NEW_ROWS,
            version, definition=definition)
        description = escaped_literal(f"{self.name}, converted from {origin}.")
        text = description + "\n\n" + logic
        write_file(root, relative, text)
        return self.finish_export(opened, text, definition, decisions_text, first, types, query)

    def finish_export(self, opened: project_9.Project, text: str, definition: str,
                      decisions_text: str, first: BatchStatement,
                      types: dict[str, dict[str, str]],
                      query: Callable[[str], pd.DataFrame] | None
                      ) -> str:
        """Build the actual file's preview and export. Mark each opt-out the logic needs."""
        root = opened.root
        path = root / table_path(self.name)
        write, _ = converting.proposed_write_of(self.ordered, first, self.database)
        checked_columns = False
        for _ in range(project.MOST_OPT_OUTS):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", UserWarning)
                    table = opened.table(self.name)
                    if checked_columns:
                        return tables_9.exported_hive(table)[0]
                    preview = table._logic.preview()
                    to_hive(preview)
                    columns, partitions = project.conversion_columns(
                        root, self.original, self.ordered, first, preview, query, types)
                    keys = project.proposed_keys_of_write(
                        preview, partitions, list(columns), write, first.newest)
                    final = self.definition(root, columns, partitions, keys) + decisions_text
                    checked_columns = True
                    if definition == final:
                        continue
                    text = text.replace(definition, final, 1)
            except (GuardRefused, LoadRefused, UserWarning) as refusal:
                changed = converting.with_opt_out(text, str(refusal))
                if changed is None:
                    raise
                text, _ = changed
            path.write_text(text, encoding="utf-8", newline="\n")
            tables_9.forget_written_modules([path])
        refuse(what=f"convert couldn't build the write of {self.name}.",
               why=f"Its query needed more than {project.MOST_OPT_OUTS} opt-outs.",
               fix=f"Split the query at {first.where()} into steps and convert again.",
               error=ValueError)

    def definition(self, root: Path, columns: dict[str, str], partitions: list[str],
                   keys: tuple[list[str], ...]) -> str:
        """The Saved table in Dev's own folder, even if the original gave a LOCATION."""
        database, short = split_table_name(self.name)
        folder = workflows.location_root(root, database)
        if not folder:
            refuse(what=f"convert couldn't choose a location for {self.name}.",
                   why="An external table needs a folder in the Dev Database for its data.",
                   fix="Fill in DEV's location_root in admin/databases.py, then convert again.",
                   error=ValueError)
        if not columns:
            refuse(what=f"convert couldn't find column names for {self.original}.",
                   why="The Saved table needs a name for each column it writes.",
                   fix="List the columns in CREATE TABLE or name each SELECT item with AS.",
                   error=ValueError)
        location = decisions.location_under(folder, self.name)
        storage = converting.storage_from_create(self.original, self.ordered)
        decisions_text, fields = _conversion_fields(columns)
        lines = [*decisions_text, f"{short} = SavedTable(",
                 f"    {escaped_literal(self.name)},", "    columns={", *fields, "    },"]
        if partitions:
            lines.append(f"    partitioned_by={escaped_literal(partitions)},")
        if keys:
            lines.append(f"    key={escaped_literal(keys[0])},")
        if "stored_as" in storage:
            lines.append(f'    stored_as={escaped_literal(storage["stored_as"])},')
        lines.append(f"    location={escaped_literal(location)},")
        return "\n".join([*lines, ")", "", ""])

    def create_alone(self, root: Path) -> str:
        """A CREATE with no INSERT has just one step and no rows to preview."""
        create = converting.create_of(self.ordered, self.original)
        columns, partitions = converting.created_columns(create)
        short = split_table_name(self.name)[1]
        return (f'"""{self.name}, created empty."""\n\n'
                "from sqlglot_composer import Statement, create_table\n"
                "from sqlglot_composer.tables_9 import SavedTable\n\n"
                + self.definition(root, columns, partitions, ())
                + 'KIND = "rebuilt"\nWRITE = None\n\n\n'
                "def write() -> Statement:\n"
                f"    return create_table({short}, may_exist=True)\n")


def _conversion_fields(columns: dict[str, str]) -> tuple[list[str], list[str]]:
    """Decision lines for unknown types and the columns that read them."""
    pending = []
    fields = []
    for number, (column, kind) in enumerate(columns.items(), start=1):
        name = escaped_literal(column)
        if kind:
            value = escaped_literal(kind)
        else:
            answer = f"COLUMN_{number}_TYPE"
            pending.append(f"{answer} = None  {project_9.OPEN_DECISION} Hive type for {name}. "
                           'Replace None with its type, such as "bigint". Until then the '
                           'table uses "string".')
            value = f'{answer} or "string"'
        fields.append(f"        {name}: {value},")
    if pending:
        pending.append("")
    return pending, fields


def _kind_and_write(kind: decisions.TableKind | None, reason: str,
                    write: decisions.TableWrite | None, why: str) -> str:
    """The proposals for the table's Decision lines."""
    reason = " ".join(reason.splitlines())
    why = " ".join(why.splitlines())
    kind_note = f"# {reason}"
    if kind is None:
        kind_note = f'{project_9.OPEN_DECISION} Choose "rebuilt" or "history" because {reason}.'
    write_note = ""
    if kind == decisions.TableKind.HISTORY and write is None:
        choices = in_words([python_literal(choice) for choice in decisions.TableWrite], "or")
        write_note = (f"  {project_9.OPEN_DECISION} Choose {choices}. "
                      "Changing WRITE leaves write() unchanged. Edit write() to match.")
    elif why:
        write_note = f"  # {why}"
    return (f"KIND = {python_literal(kind)}  {kind_note}\n"
            f"WRITE = {python_literal(write)}{write_note}")
