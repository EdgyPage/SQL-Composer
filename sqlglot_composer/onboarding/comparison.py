"""Compare rows in the Dev Database with an original table or query."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from . import converting
from .. import project, project_log, saved_tables
from ..core.refusals import need_warehouse_call, refuse
from ..core.run_values import Hivevar, filled_query, tag_value_as_hive
from ..core.script_tags import tags_in
from ..sql_builder.core.shared import hive_variables_in, in_words, python_literal
from ..core.tables import TABLE_NAME
from .conversion import DATABASE_WORD, ORIGINAL_DATABASE
from .scripts import described_columns
from .files import project_file, project_folder, put_back_written_files, table_path
from ..saved_tables import answered_tags, variables_set_by
from .compared_rows import (
    ColumnPairs, ComparedRows, compare_table_rows, not_compared_for_guesses,
    original_query_heading, original_table_heading_and_query, paired_columns, write_compare_md,
)


def compare(table: saved_tables.SavedTable, *,
            query: Callable[[str], pd.DataFrame] | None = None) -> None:
    """Check a converted Saved table's rows without changing the warehouse.

    From the Project folder or admin/, load the Saved table that convert made.

        table = project.table("mart_dev.slow")

    convert writes files. compare needs the rows in the Dev Database. If the Dev
    table exists but needs rows, check its Decisions and review table.hive() first.
    Use table.write(execute) only if you intend to add or replace rows. Skip that
    step if the rows you want to check are already there.

    To check the stored rows, pass query=query. The required query function takes
    Hive text and returns the rows as a DataFrame.

        onboarding.compare(table, query=query)

    compare reads slow.original.hql to choose what to check against the stored rows.

    - If the script creates or writes a different table, compare reads that table's
      stored rows. It sorts the Partition names both tables share and checks the last
      one. For example, team=ops comes after team=data. Without Partitions it checks
      every row. If the script has no CREATE for that table, compare asks for its columns
      with DESCRIBE. It pairs them with yours by position, not by name. If you renamed a
      column in the .py file, it guesses the pair from the order, and says so.
    - For a SELECT alone or a single write to the Dev table itself, compare runs only
      the query. It fills each Script tag automatically from its Decision line in
      slow.py and calls each Run value function at comparison time. Leave the
      .original.hql file unchanged.

    An INSERT into the Dev table that specifies a Partition selects it for comparison.
    For a workbook that writes one team at a time, set the Decision in the table's
    .py file to the team you want to check, for example TEAM = "ops". After an edit,
    save the file: compare reads it, and the Building blocks it imports, as you last
    saved them.

    Open tables/mart_dev/slow.compare.md for row counts and examples of differences.
    The report keeps one result per Partition until you write the table again.
    """
    if not isinstance(table, saved_tables.SavedTable):
        refuse(what="compare needs a converted Saved table.",
               why="It checks the rows you wrote against the original.",
               fix='Pass the table as in onboarding.compare(project.table("mart_dev.slow"), '
               "query=query).",
               error=TypeError)
    need_warehouse_call("compare", "query", query,
                        "Your query function takes Hive text and returns a DataFrame.")
    root = project_folder("compare")
    dev = table._name
    relative = Path(table_path(dev))
    file = project_file(root, relative.as_posix())
    if file != table._logic.file_path():
        refuse(what=f"{dev} came from another file.",
               why="compare reads the original beside the Saved table in this Project.",
               fix="Open this Project and pass its own table, as in "
               f"onboarding.compare(project.table({python_literal(dev)}), query=query).",
               error=ValueError)
    original = project_file(root, relative.with_suffix(".original.hql").as_posix())
    report = project_file(root, relative.with_suffix(".compare.md").as_posix())
    if not original.is_file():
        refuse(what=f"{dev} has no {original.name} beside {file.name}.",
               why="compare needs the original Hive saved by convert.",
               fix=f"Restore {original.name} or convert the original again.",
               error=FileNotFoundError)
    logged = project_log.logged_sends(file, dev, query)
    with (saved_tables.table_read_afresh(table, "onboarding.compare(...)") as table_as_saved,
          put_back_written_files(root, "compare", dev) as files):
        saved_tables.check_columns(table_as_saved)
        try:
            heading, result, answered = _compare_original(table_as_saved, original, logged)
        except converting.ConversionRefused as why:
            refuse(what=f"compare couldn't read {original.name}.",
                   why=f"{why}.",
                   fix=f"Check the Hive and restore {original.name} from the conversion.",
                   error=ValueError)
        files.keep(report)
        write_compare_md(report, heading, result, answered,
                         last_write=_last_logged_write(root, dev))
    print(f"{dev} {result.summary.rstrip('.')}. See {report.relative_to(root).as_posix()}.")


def _compare_original(table: saved_tables.SavedTable, file: Path,
                      query: Callable[[str], pd.DataFrame]
                      ) -> tuple[str, ComparedRows, list[str]]:
    """Use the original warehouse table when there is one. A workbook can name Dev
    itself as its INSERT target. In that case only the query can serve as the original."""
    dev = table._name
    tags = table._logic._file_names.get("TAGS", {})
    text = file.read_text(encoding="utf-8")
    database = "default"
    if text.startswith(ORIGINAL_DATABASE):
        database, _, text = text.removeprefix(ORIGINAL_DATABASE).partition("\n")
        if not DATABASE_WORD.fullmatch(database):
            raise converting.ConversionRefused("the Database in the first line is invalid")
    original = converting.comparison_target(file.name, text, database, dev)
    if original.table is not None:
        if not TABLE_NAME.fullmatch(original.table):
            raise converting.ConversionRefused("the original needs a Database and table name")
        heading, result = _compare_original_table(table, original, query)
        return heading, result, answered_tags(tags)
    text = original.text
    named = {}
    hive, unfilled = _query_from_decisions(table, text, tags)
    partition = None
    if not unfilled:
        hive, partition = converting.comparison_query(
            hive, dev, database, list(table._columns), table._partitioned_by)
        columns = converting.columns_named(hive, target=list(table._columns))
        hive, named = columns.hive, columns.renamed
    heading = original_query_heading(dev, file.name, named)
    result = compare_table_rows(table, query, None, hive, unfilled, partition)
    return heading, result, []


def _compare_original_table(table: saved_tables.SavedTable,
                            original: converting.ComparisonTarget,
                            query: Callable[[str], pd.DataFrame]) -> tuple[str, ComparedRows]:
    """Compare with the original's stored rows, each of its columns paired with the Saved
    table's its place fills. Where its Hive doesn't list its columns, DESCRIBE does."""
    if original.text:
        named = converting.columns_named(original.text, target=list(table._columns)).renamed
        found = {*named, *(name.lower() for name in table._columns)}
        left_out = [name for name in original.created if name not in found]
        pairs = ColumnPairs(named, left_out=left_out)
    else:
        # When the original can't be described, its read says why.
        theirs = original.created or list(described_columns(original.table, query))
        pairs = paired_columns(original.table, theirs or original.listed, original.selected,
                               table)
    heading, hive = original_table_heading_and_query(table, original.table, pairs,
                                                     has_names=not original.text)
    result = compare_table_rows(table, query, original.table, hive, pairs.unpaired, None,
                                pairs.named)
    unsure = not_compared_for_guesses(table, pairs, result)
    if unsure is None:
        return heading, result
    # The pairs may be wrong, so the report doesn't say them.
    heading, _ = original_table_heading_and_query(table, original.table, ColumnPairs({}))
    return heading, unsure


def _query_from_decisions(table: saved_tables.SavedTable, hive: str, tags: dict[str, object]
                          ) -> tuple[str, str]:
    """Fill a query with the original tag names in TAGS. Call each Run value once,
    on the current Run day, only when all the query's Script tags have answers."""
    needed = list(dict.fromkeys(tag.name for tag in tags_in(hive)))
    answered = answered_tags(tags)
    missing = [project.decision_tag(name) for name in needed if name not in answered]
    if missing:
        return "", _unanswered_decisions(table, missing)
    file = table._logic.file_path().name
    try:
        hive = _run_values_in_place(hive, tags)
        settings = table._logic.session_settings
        variables = {}
        if settings is not None and hive_variables_in(hive):
            variables = variables_set_by(settings()._lines)
        filled, unfilled = filled_query(hive, tags, {}, variables, table._name)
    except Exception as error:  # noqa: BLE001 - the user's Run value can raise anything
        return "", (f"check the Run value in {file} and run onboarding.compare again. "
                    f"{error}")
    if unfilled:
        unset = hive_variables_in(unfilled)
        if unset:
            lines = in_words([f"SET {name}=..." for name in unset])
            return "", (f"no SET line gives {in_words(list(unset.values()))}. In {file}, set "
                        f"the value in session_settings(), as {lines} does, and run "
                        "onboarding.compare again")
        return "", f"check the Decisions in {file}. {unfilled}"
    # A Hivevar can have a Script tag of its own on its SET line.
    remaining = [project.decision_tag(tag.name) for tag in tags_in(filled)]
    if remaining:
        return "", _unanswered_decisions(table, list(dict.fromkeys(remaining)))
    return filled, ""


def _run_values_in_place(hive: str, tags: dict[str, object]) -> str:
    """Two functions with the same Python name can give different Run values.
    Call each once and write its value with the quotes of each place it stands."""
    values = {}
    pieces = []
    start = 0
    for tag in tags_in(hive):
        answer = tags[tag.name]
        if isinstance(answer, Hivevar):
            answer = answer.default
        if not callable(answer):
            continue
        if id(answer) not in values:
            values[id(answer)] = answer()
        value = tag_value_as_hive(values[id(answer)], quoted=tag.quoted)
        pieces.extend([hive[start:tag.start], value])
        start = tag.end
    pieces.append(hive[start:])
    return "".join(pieces)


def _unanswered_decisions(table: saved_tables.SavedTable, missing: list[str]) -> str:
    """Name the open Decision even when its Python name differs from the original tag."""
    file = table._logic.file_path()
    waiting = []
    for line in project.open_decision_lines(file, file.name):
        if any(tag in line for tag in missing):
            waiting.append(line)
    return (f"answer {in_words(missing)} in {file.name}. "
            + " ".join(waiting)).rstrip(". ")


def _last_logged_write(root: Path, dev: str) -> str:
    """The last write that reached this table. The entry number tells apart two writes made
    in the same second."""
    last = ""
    for write in project_log.writes_that_reached_a_table(root):
        if write.table == dev:
            last = f"write {write.number} at {write.when}"
    return last
