"""Convert a Formula workbook to the same files as Hive in a Project."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import converting, pivot_filters, workbook_conversion
from .. import project
from ..core.refusals import refuse
from ..sql_builder.core.shared import (escaped_literal, in_words, python_literal,
                                       split_table_name)
from ..project import in_small_letters
from ..project_files import python_text
from .workbook_conversion import WorkbookFinal
from ..sql_builder.workbooks import check
from ..sql_builder.workbooks.pivot_hive import ConvertedPivotFilter
from .conversion import (check_conversion_statements, converted_from_line, name_in_dev,
                         save_conversion)
from .files import given_file, project_folder, table_path
from ..decision_types import PivotFilterAnswer
from .scripts import conversion_plan
from ..project_databases import dev_database


# What starts the comment in a table's file that says which value of a Pivot filter it holds.
_HOLDS_ONE_VALUE = "# This table holds"


def convert_workbook(file: str | Path, *, database: str = "default",
                     query: Callable[[str], pd.DataFrame] | None = None,
                     rename: dict[str, str] | None = None,
                     sources: dict[str, str] | None = None,
                     filters: dict[str, dict[str, str]] | None = None,
                     overwrite: dict[str, str] | None = None) -> None:
    """Write local table files for the results of a Formula workbook.

    Set DEV in admin/databases.py to the Database where you want to write the results.
    Run this in the Project folder or admin/. The database= argument names the Database
    the workbook samples. For example, if job_hours.xlsx samples ops.job_events, run

    convert_workbook("job_hours.xlsx", database="ops")

    A calculation that nothing else in the workbook reads is a final. In this example,
    PivotTable1 is a final. With DEV set to mart_dev, you get tables/mart_dev/teams_pivot.py
    and teams_pivot.hql, with the original query beside them. Running the
    exported Hive writes the rows to the warehouse. The workbook stays as you saved it.
    The Workbook check compares the workbook's own Hive and saved cells on this computer.

    An existing source in tables/ stays as it is. For a missing source, pass query=query
    to read its columns with DESCRIBE, or leave out query to use the workbook's cells
    and check the types yourself. If the warehouse can't describe a source, its columns come
    from the cells too, and the call says so.

    To accept a proposed name, source or Pivot filter, replace None with "keep" on its
    Decision line in the .py file. Editing that line changes no rows. To change a
    proposal, run convert_workbook again. To get the call to run, write the value you want
    on that line, then run print(project.check()). For example, pass
    rename={"PivotTable1": "hours_by_job"} to name the result hours_by_job, or
    sources={"ops.job_events": "raw.runs"} to read raw.runs instead of ops.job_events.

    A PivotTable keeps its saved selection. To show every team in a team column, pass
    filters={"PivotTable1": {"team": "fold"}}. Use "batch" to write one team's Partition
    per run. Give the team on the Script tag Decision line in the table's .py file,
    for example TEAM = "finance". Use "tables" to make a table per team from the
    values saved in the workbook.

    A value filter such as Top 10 takes only "keep" or "fold" (include every item).
    When a formula reads the pivot, a slicer on it takes "keep" or "tables". See each
    Decision line for the final's name, the field and the choices for that filter.

    If a file exists, copy the printed OVERWRITE dictionary, change "overwrite" to "keep"
    for files to leave alone and run again with overwrite=OVERWRITE. To apply a new
    filter, overwrite both the table's .py and .hql. If you keep the .py, the new .hql
    uses the logic in that file. Replaced files go to admin/removed/.
    """
    call = f"convert_workbook({python_literal(Path(file).name)}, ...)"
    root = project_folder(call)
    path = given_file(root, file)
    dev = in_small_letters(dev_database(root, call))
    _check_workbook_file(call, root, path)
    if not isinstance(database, str) or not database.isidentifier() or not database.isascii():
        refuse(what=f"{database!r} isn't a Database name.",
               why="The workbook needs one Database for its source tables.",
               fix='Give a name such as database="ops".', error=ValueError)
    database = database.lower()
    book = workbook_conversion.read_workbook_or_refuse(call, path)
    converted = workbook_conversion.workbook_finals(call, path, database, {}, book)
    try:
        actual_sources = sources
        if isinstance(sources, dict):
            actual_sources = {table: in_small_letters(actual)
                              for table, actual in sources.items()}
        plan = _workbook_plan(converted, dev, database, rename or {}, actual_sources or {},
                              filters or {})
        # Even a batch INSERT already has its final Dev name.
        table_names = {table: split_table_name(table)[1] for table in plan.decisions}
        names, ordered = conversion_plan(call, plan.statements, dev, table_names)
        checked = check.check_workbook(book, path.name, plan.checks, database)
        left_behind = _leftover_table_lines(root, dev, converted.finals, list(names.values()))
        save_conversion(root, ordered, names, database, query, overwrite, call,
                        samples=plan.samples, workbook_decisions=plan.decisions)
    except converting.ConversionRefused as why:
        refuse(what=f"{call} couldn't convert the workbook's Hive.",
               why=f"{why}.",
               fix="Check the calculation in a copy of the workbook and convert the copy.",
               error=ValueError)
    notes = list(dict.fromkeys(plan.notes))
    report = check.report_lines(checked)
    print("\n".join([*notes, *left_behind, *report]))


def _leftover_table_lines(root: Path, dev: str, finals: list[WorkbookFinal],
                          names: list[str]) -> list[str]:
    """How to take out each table an earlier "tables" answer made for one value of a Pivot
    filter, which this conversion no longer makes. Its file says which final it is from."""
    lines = []
    for path in sorted((root / table_path(f"{dev}.x")).parent.glob("*.py")):
        name = f"{dev}.{path.stem}"
        text = python_text(path)
        made_from = [final.final for final in finals
                     if text.startswith(converted_from_line(name, final_script(final)))]
        if made_from and _HOLDS_ONE_VALUE in text and name not in names:
            lines.append(f"{name} holds one value of {made_from[0]}, from an earlier "
                         "conversion, and this one doesn't write it. If nothing needs it, run "
                         f"project.table({python_literal(name)}).remove(), which moves its "
                         "files into admin/removed/ and leaves the warehouse's table as it is.")
    return lines


def _check_workbook_file(call: str, root: Path, path: Path) -> None:
    """Check the file given before reading the workbook in place."""
    if path.suffix.lower() == workbook_conversion.OLD_WORKBOOK:
        workbook_conversion.refuse_an_old_workbook(call, path.name)
    if not workbook_conversion.is_workbook(path.name):
        refuse(what=f"{call} needs a Formula workbook.",
               why="The workbook reader opens .xlsx and .xlsm files.",
               fix="Save the workbook as an .xlsx file and give its name.", error=ValueError)
    if not path.is_file():
        shown = path.relative_to(root).as_posix() if path.is_relative_to(root) else path
        refuse(what=f"{call} couldn't find {shown}.",
               why="A path starts in the folder you're working in, or at the Project's top.",
               fix='Check the path or save the file beside the notebook and give its name.',
               error=FileNotFoundError)


def _check_workbook_keys(argument: str, answers: Mapping[str, object],
                         known: list[str]) -> None:
    """An answer needs to name something this workbook actually holds."""
    if not isinstance(answers, dict):
        refuse(what=f"convert_workbook needs a dictionary for {argument}.",
               why="Each answer goes with the name it applies to.",
               fix=f"Leave out {argument} to see the proposed choices first.", error=ValueError)
    unknown = [python_literal(key) for key in answers if key not in known]
    if unknown:
        names = in_words([python_literal(name) for name in known]) or "none"
        refuse(what=f"convert_workbook couldn't find {in_words(unknown)} for {argument}.",
               why=f"The names available here are {names}.",
               fix="Check each name against the workbook, including capital letters.",
               error=ValueError)


@dataclass
class _WorkbookPlan:
    """What the reader gives the common file writer, plus the original finals to check."""

    statements: list[converting.BatchStatement] = field(default_factory=list)
    samples: dict[str, dict[str, str]] = field(default_factory=dict)
    decisions: dict[str, str] = field(default_factory=dict)
    checks: list[check.FinalHive] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # What this conversion was called with, to show the call for another choice.
    call_keywords: dict[str, object] = field(default_factory=dict)

    def add_final(self, final: WorkbookFinal, name: str, database: str, renamed: bool,
                  sources: dict[str, str], filters: dict[str, str]) -> None:
        """Each Pivot filter can change the query or give a query per value."""
        keyed = pivot_filters.pivot_filter_keys(final.filters)
        _check_filter_answers(final, keyed, filters)
        slices = pivot_filters.table_slices(name, keyed, filters)
        for table, values_by_filter in slices.items():
            table_path(table)
            if table in self.decisions:
                refuse(what=f"Two workbook results would both be saved as {table}.",
                       why="Each needs its own file.",
                       fix=f"Give {final.final} a different name with rename=.",
                       error=ValueError)
            answers = []
            for key, written in keyed.items():
                answer = PivotFilterAnswer(filters.get(key, "keep"))
                answers.append((written, answer, values_by_filter.get(key)))
            self.statements += _workbook_query(final, table, answers, database, sources)
            self.decisions[table] = _workbook_decisions(
                final, table, renamed, self.call_keywords, keyed, filters, values_by_filter)
            self.notes += workbook_conversion.notes_retargeted_to(final, table)
        self.notes += _tables_choice_note(final, keyed, filters)
        first, *beside = slices
        changed = pivot_filters.answered_since_converted(keyed, filters, slices[first])
        self.checks.append(check.FinalHive(final.final, first, final.hive,
                                                    as_converted=changed, beside=tuple(beside)))


def _workbook_plan(workbook: workbook_conversion.ConvertedWorkbook, dev: str, database: str,
                   rename: dict[str, str], sources: dict[str, str],
                   filters: dict[str, dict[str, str]]) -> _WorkbookPlan:
    """Collect every final before checking any existing files, even for a single workbook."""
    rename = {final: name_in_dev(new, dev, "convert_workbook(...)")
              for final, new in rename.items()}
    call_keywords = {"database": database, "rename": rename, "sources": sources,
                     "filters": filters}
    plan = _WorkbookPlan(notes=list(workbook.notes), call_keywords=call_keywords)
    finals = [final for final in workbook.finals if not final.to_fill_in]
    names = [final.final for final in finals]
    _check_workbook_keys("rename=", rename, names)
    _check_workbook_keys("filters=", filters, names)
    for final_name, short in rename.items():
        if not isinstance(short, str) or short.lower() != short:
            refuse(what=f"convert_workbook can't name {final_name} {short!r}.",
                   why="A table name is text in lowercase, as Hive reads it.",
                   fix='Give a name such as "job_costs".', error=ValueError)
        table_path(f"{dev}.{short}")
    samples = {}
    for final in finals:
        for source in final.sources:
            samples[source.table] = source.columns
    _check_workbook_keys("sources=", sources, list(samples))
    for proposed, columns in samples.items():
        actual = sources.get(proposed, proposed)
        table_path(actual)
        plan.samples[actual.lower()] = columns
    for final in workbook.finals:
        if final.to_fill_in:
            plan.notes.append(f"{final.final} of {workbook.file} needs names for "
                              f"{in_words(final.to_fill_in)}. Fill them in and convert again.")
            continue
        given = workbook_conversion.named_final(final.final, rename)
        short = final.table if given is None else given
        name = f"{dev}.{short}"
        plan.add_final(final, name, database, given is not None, sources,
                       filters.get(final.final, {}))
    if not plan.statements:
        refuse(what=f"{workbook.file} has no final ready to save.",
               why=" ".join(plan.notes),
               fix="Name each Table and column as the database names it.", error=ValueError)
    check_conversion_statements(plan.statements)
    return plan


def final_script(final: WorkbookFinal) -> str:
    """A final as a script's name, such as "PivotTable1 of runs.xlsx"."""
    return f"{final.final} of {final.workbook}"


def _workbook_query(final: WorkbookFinal, table: str,
                    answers: list[tuple[ConvertedPivotFilter, PivotFilterAnswer, object]],
                    database: str, sources: dict[str, str]) -> list[converting.BatchStatement]:
    """A batch needs the INSERT now so its filter and Partition take the same Script tag."""
    script = final_script(final)
    hive = final.hive
    if sources:
        # Point only qualified reads at the user's sources, leaving local WITH names alone.
        [query] = converting.batch_statements([(script, hive)], database, table)
        hive = converting.with_dev_names(query, sources, "")
    batches = [written for written, answer, _ in answers if answer == PivotFilterAnswer.BATCH]
    if batches:
        [query] = converting.batch_statements([(script, hive)], database, table)
        hive = converting.insert_hive(query, {table: table}, database, overwrite=True)
    hive = pivot_filters.hive_answered(hive, answers)
    statements = converting.batch_statements([(script, hive)], database, table)
    if batches:
        [write] = statements
        partitions = converting.insert_partitions(write)
        if len(set(partitions)) != len(batches):
            refuse(what=f"{final.final} can't write a separate Partition for each batch.",
                   why="One run could replace rows from another run.",
                   fix='Use "keep" for the saved selection or "tables" for a table per value.',
                   error=ValueError)
    return statements


def _check_filter_answers(final: WorkbookFinal, keyed: dict[str, ConvertedPivotFilter],
                          answers: dict[str, str]) -> None:
    """Refuse a filter answer the workbook's own Hive can't take before writing any files."""
    _check_workbook_keys(f"the filters of {final.final}", answers, list(keyed))
    for key, answer in answers.items():
        if answer not in list(PivotFilterAnswer):
            choices = _filter_choices(final, keyed[key])
            refuse(what=f"{answer!r} isn't a Pivot filter choice for {key} in {final.final}.",
                   why="The choice says which rows to keep and how to group them.",
                   fix=f"Choose {_choices_in_words(choices)}.", error=ValueError)
        answer_kind = PivotFilterAnswer(answer)
        problem = pivot_filters.answer_problem(final.hive, keyed[key], answer_kind)
        if problem:
            choices = _filter_choices(final, keyed[key])
            refuse(what=f"{final.final} can't use {answer!r} for {key}.",
                   why=f"{problem}.",
                   fix=f"In filters=, choose {_choices_in_words(choices)}.", error=ValueError)


def _filter_choices(final: WorkbookFinal, written: ConvertedPivotFilter) -> list[str]:
    """The answers this filter can take in its own step of the workbook's query."""
    return [answer.value for answer in PivotFilterAnswer
            if pivot_filters.answer_problem(final.hive, written, answer) is None]


def _choices_in_words(choices: list[str]) -> str:
    return in_words([escaped_literal(choice) for choice in choices], last="or")


def _convert_again_call(final: WorkbookFinal, call_keywords: dict[str, object], argument: str,
                        keys: list[str], choice: str) -> str:
    """The convert_workbook call that makes this conversion again with one choice changed. That
    choice comes last, where check() reads which one the Decision line is about."""
    keywords = copy.deepcopy(call_keywords)
    answers = keywords.pop(argument)
    keywords[argument] = answers
    *outer_keys, last_key = keys
    for key in outer_keys:
        inner_answers = answers.pop(key, {})
        answers[key] = inner_answers
        answers = inner_answers
    answers.pop(last_key, None)
    answers[last_key] = choice
    return project.convert_workbook_call(final.workbook, keywords)


def _workbook_decisions(final: WorkbookFinal, name: str, renamed: bool,
                        call_keywords: dict[str, object],
                        keyed: dict[str, ConvertedPivotFilter], filters: dict[str, str],
                        values_by_filter: dict[str, object]) -> str:
    """Each proposal is in use until the user confirms it or converts with another choice."""
    lines = []
    if final.proposed and not renamed:
        again = _convert_again_call(final, call_keywords, "rename", [final.final], "my_report")
        lines.append(_proposal_line("NAME", f"{name} is proposed because {final.proposed}. "
                                    f"To change it, run {again}"))
    for number, source in enumerate(final.sources, start=1):
        lines.append(_source_line(final, call_keywords, f"SOURCE_{number}", source.table,
                                  source.where))
    for number, (field_name, written) in enumerate(keyed.items(), start=1):
        lines.append(_filter_line(final, call_keywords, f"PIVOT_FILTER_{number}", field_name,
                                  written, filters.get(field_name)))
    if pivot_filters.layer_counts(keyed):
        lines.append(f"# {_tables_choice_in_words(keyed)}")
    for key, value in values_by_filter.items():
        shown = pivot_filters.value_shown(value)
        lines.append(f"{_HOLDS_ONE_VALUE} {escaped_literal(key)} = {escaped_literal(shown)}")
    return "".join(f"\n{line}" for line in lines)


def _tables_choice_in_words(keyed: dict[str, ConvertedPivotFilter]) -> str:
    """How many tables a table per value makes, on one line though a value may break its own."""
    layers = " ".join(pivot_filters.layers_in_words(keyed).splitlines())
    return f'With the "tables" choice, {layers}'


def _tables_choice_note(final: WorkbookFinal, keyed: dict[str, ConvertedPivotFilter],
                        filters: dict[str, str]) -> list[str]:
    """The count to print while a filter that can take "tables" has no answer in filters=."""
    if any(key not in filters and PivotFilterAnswer.TABLES in _filter_choices(final, written)
           for key, written in keyed.items()):
        return [f"{final.final}: {_tables_choice_in_words(keyed)}."]
    return []


def _source_line(final: WorkbookFinal, call_keywords: dict[str, object], decision: str,
                 table: str, where: str) -> str:
    """The Decision line for the table one Table of the workbook samples."""
    again = _convert_again_call(final, call_keywords, "sources", [table], "ops.my_table")
    change = f"To change it, run {again}"
    if table in call_keywords["sources"]:
        return _converted_line(decision, call_keywords["sources"][table], where, change)
    return _proposal_line(decision, f"{where} stands for {table}. {change}")


def _filter_line(final: WorkbookFinal, call_keywords: dict[str, object], decision: str,
                 field_name: str, written: ConvertedPivotFilter, answer: str | None) -> str:
    """The Decision line for one Pivot filter. `answer` is what filters= gave for it."""
    change = "Editing this line leaves the rows unchanged."
    choices = _filter_choices(final, written)
    others = [choice for choice in choices if choice != (answer or "keep")]
    if others:
        again = _convert_again_call(final, call_keywords, "filters", [final.final, field_name],
                                   others[0])
        change += (f" In filters=, choose {_choices_in_words(choices)} and overwrite both .py "
                   f"and .hql. For example, run {again}")
    if answer is not None:
        return _converted_line(decision, answer, escaped_literal(field_name), change)
    note = pivot_filters.pivot_filter_in_words(written)
    return _proposal_line(decision, f"With this Pivot filter, {note}. {change}")


def _converted_line(decision: str, value: str, about: str, change: str) -> str:
    """A Decision the user already made in the call."""
    text = escaped_literal(value)
    return (f"{decision} = {text}  # {' '.join(about.splitlines())}. "
            f"{project.CONVERTED_WITH}{text}. {change}")


def _proposal_line(decision: str, note: str) -> str:
    """Even a field or value containing a line break stays in its comment."""
    return (f"{decision} = None  {project.OPEN_DECISION} "
            f'{project.ACCEPT_PROPOSAL} {" ".join(note.splitlines())}')
