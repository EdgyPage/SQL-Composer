"""A table compared with its original: the Partition to compare them on, the two queries, and
the results compare.md keeps.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from .. import unchecked
from ..comparisons import compare_with_original
from ..core.clauses import FROM, SELECT, statement
from ..core.conditions import all_of, equals
from ..core.describe import show_partitions
from ..core.run_values import HIVE_DEFAULT_PARTITION, listed_text
from ..sql_builder.core.shared import (
    counted, in_words, possessive, python_literal, singular_or_plural, split_table_name,
)
from ..core.tables import Table, Verdict, all_columns, check_key, table_node
from ..sql_builder.core.trees import Node
from ..sql_builder.core.writing import hive_text
from ..project_files import file_text
from ..saved_tables import FAILED, NOT_COMPARED, PASSED

COMPARED_AT = "Compared at "
CHECKED_AT = "Checked at "
# Each result compare.md keeps, one for each Partition compared, starts on a line of its own:
# "## dt = '2026-09-24'", or "## Every row" for a table compared whole.
RESULT_HEADING = "## "


def compared_times(text: str) -> list[str]:
    """When each result of a compare.md's text was compared, as its Compared at line says,
    such as 2026-10-31 09:30:00, or checked, for one not compared."""
    return [line.removeprefix(COMPARED_AT).removeprefix(CHECKED_AT).rstrip(".")
            for line in text.split("\n") if line.startswith((COMPARED_AT, CHECKED_AT))]


def compare_results(text: str) -> dict[str, str]:
    """Each result a conversion/compare.md's text keeps, by the Partition it was compared on,
    as its RESULT_HEADING line names it. A compare.md from before 8.2 holds one result and no
    such line: it is kept under ""."""
    _, _, rest = text.partition(f"\n{RESULT_HEADING}")
    if rest:
        results = {}
        for block in rest.split(f"\n{RESULT_HEADING}"):
            compared_on, _, said = block.partition("\n")
            results[compared_on] = said.strip("\n")
        return results
    for status in (PASSED, FAILED):
        _, _, rest = text.partition(f"\n{status}")
        if rest:
            return {"": f"{status}{rest}".rstrip("\n")}
    return {}


class ComparedRows(NamedTuple):
    """The short answer of a compare, and its section in the report."""

    summary: str
    section: str
    text: str
    rows_differ: bool = False


def compare_table_rows(table: Table, query: Callable[[str], pd.DataFrame], original: str | None,
                       hive: str, unfilled: str, partition: dict[str, object] | None,
                       named: dict[str, str] | None = None) -> ComparedRows:
    """Compare a converted table with the rows of the original table or query, then check
    its Key. `named` holds each column the original names otherwise, with its name here."""
    columns = table._partitioned_by
    if unfilled:
        return ComparedRows(f"not compared: {unfilled}", _compared_on(None, not columns),
                            _not_compared_text(unfilled))
    copy = statement(SELECT(all_columns(table)),
                     FROM(table, reads_all_partitions=bool(columns)))
    verdict, stopped = None, ""
    try:
        chosen, described = None, "every row: it has no Partitions"
        if columns:
            chosen, described = _partition_to_compare(query, table, original,
                                                      partition, named or {})
        if chosen is not None or not columns:
            verdict = compare_with_original(copy, hive, query=query, partition=chosen)
    # Whatever stops the compare, such as a table not there yet, is its result.
    except Exception as error:  # noqa: BLE001
        stopped = str(error).strip() or type(error).__name__
        first = stopped.splitlines()[0].strip().removeprefix("What happened:").strip()
        described = f"couldn't compare: {first}"
    passed = verdict is not None and verdict.ok
    verdicts = [] if verdict is None else [verdict]
    if passed and table._key:
        # Its rows match the original's: the Key they are told apart by must hold on them too.
        key_verdict, stopped = _key_checked(table, query, chosen)
        passed = key_verdict is not None and key_verdict.ok
        if key_verdict is None:
            described += f"; but its Key ({', '.join(table._key)}) couldn't be checked"
        else:
            verdicts.append(key_verdict)
        if key_verdict is not None and not passed:
            described += f"; but its Key ({', '.join(table._key)}) repeats"
    summary = f"{_PASSED_OR_FAILED[passed]}, {described.removeprefix('compared ')}"
    return ComparedRows(summary, _compared_on(chosen, not columns),
                        _compare_text(passed, described, verdicts, stopped),
                        verdict is not None and not verdict.ok)


def original_query_heading(dev: str, file: str, named: dict[str, str]) -> str:
    """The report heading for a comparison with the table's original query."""
    heading = f"# {dev} against its query, in {file}\n\n"
    if file.endswith(".original.hql"):
        rows = (f"The Statement reads {possessive(dev)} rows as stored in the warehouse. "
                "The original is what the query returns when you compare.")
    else:
        rows = _legacy_comparison_rows(dev, "its query")
    return heading + rows + _column_pairs(named)


def _legacy_comparison_rows(dev: str, original: str) -> str:
    """Frozen 8.13 reports always use 's, even after a name ending in s."""
    return f"Below, the Statement is {dev}'s rows, and the original {original}'s."


@dataclass
class ColumnPairs:
    """The original's columns the Saved table names otherwise, with their names there; of
    those, the ones guessed from the columns' order; the original's columns the Saved table
    lacks; and, where the columns don't pair, why not and what to do."""

    named: dict[str, str]
    guessed: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    unpaired: str = ""


def paired_columns(original: str, theirs: list[str], selected: list[str],
                   table: Table) -> ColumnPairs:
    """Pair each column of the original table, of those `theirs` lists, with the Saved table's.
    `selected` holds the names convert gave the columns at those same places where only the
    script's SELECT named them. A column renamed in the file since is paired in order, a
    guess, partition columns apart. `theirs` is empty where nothing says the original's."""
    columns = list(table._columns)
    names_here = _names_at_their_places(theirs, selected, columns)
    by_lower = {column.lower(): column for column in columns}
    paired = {old: by_lower[name.lower()] for old, name in zip(theirs, names_here, strict=True)
              if name.lower() in by_lower}
    old = [column for column in theirs if column not in paired]
    new = _only_in_the_first(columns, list(paired.values()))
    if not theirs or not new:
        return ColumnPairs(_with_another_name(paired), left_out=old)
    their_partitions = theirs[len(theirs) - len(table._partitioned_by):]
    # Each table's own columns, then its partition columns, as Hive holds the two apart.
    old_groups = _partitions_apart(old, their_partitions)
    new_groups = _partitions_apart(new, table._partitioned_by)
    if [len(group) for group in old_groups] == [len(group) for group in new_groups]:
        guesses = dict(zip(old_groups[0] + old_groups[1], new_groups[0] + new_groups[1],
                           strict=True))
        return ColumnPairs(_with_another_name({**paired, **guesses}), list(guesses))
    only_theirs = ""
    if old:
        only_theirs = f"only {original} has {in_words(old)}, and "
    file = f"{split_table_name(table._name)[1]}.py"
    return ColumnPairs({}, unpaired=(
        f"{only_theirs}only {table._name} has {in_words(new)}, so its columns don't "
        f"pair with the original's. In {file}, give the table the original's columns, "
        "then run onboarding.compare again"))


def _names_at_their_places(theirs: list[str], selected: list[str], columns: list[str]
                           ) -> list[str]:
    """What convert named the column at each of the original's places: as `theirs` has it, or
    as `selected`, the script's SELECT, does, whichever the Saved table's `columns` follow."""
    if len(selected) != len(theirs) or columns == theirs:
        return theirs
    if columns == selected:
        return selected
    renamed = len(_only_in_the_first(columns, theirs))
    if len(_only_in_the_first(columns, selected)) < renamed:
        return selected
    return theirs


def _with_another_name(paired: dict[str, str]) -> dict[str, str]:
    return {old: new for old, new in paired.items() if old.lower() != new.lower()}


def _partitions_apart(columns: list[str], partitions: list[str]) -> list[list[str]]:
    """A table's own columns, and its partition columns, of those given."""
    return [_only_in_the_first(columns, partitions),
            [column for column in columns if column in partitions]]


def not_compared_for_guesses(table: Table, pairs: ColumnPairs, result: ComparedRows
                       ) -> ComparedRows | None:
    """The result where rows differ by two or more guessed pairs, which may be the fault;
    None where the result stands."""
    if len(pairs.guessed) < 2 or not result.rows_differ:
        return None
    new = [pairs.named[old] for old in pairs.guessed]
    file = f"{split_table_name(table._name)[1]}.py"
    why = (f"{file} names {in_words(new)} where the original has {in_words(pairs.guessed)}. "
           "compare guessed which is which from their order, and the rows differ that way, so "
           f"the guess or the rows may be wrong. {_renamed_as_the_original(table, new, file)}")
    return ComparedRows(f"not compared: {why}", result.section, _not_compared_text(why))


def _renamed_as_the_original(table: Table, columns: list[str], file: str) -> str:
    """How to give a Saved table's `columns` the original's names, in the warehouse and in its
    file, for compare to pair them by name; and that yours can come back."""
    if any(column in table._partitioned_by for column in columns):
        return (f"In {file}, give those columns the original's names everywhere it uses them. "
                "Hive can't rename a partition column, so drop the table with "
                "table.change(execute, drop_table=True), create and write it again, then run "
                "onboarding.compare again")
    rename = ", ".join(f'{python_literal(column)}: "..."' for column in columns)
    return (f"Give each the original's name with table.change(execute, rename={{{rename}}}), "
            f"and use those names in {file}'s query. Then run onboarding.compare again. Once "
            "it passes, you can rename the columns back the same way")


def _only_in_the_first(columns: list[str], others: list[str]) -> list[str]:
    """The columns `others` lacks, whatever the case of a name, as Hive reads one."""
    lower = {column.lower() for column in others}
    return [column for column in columns if column.lower() not in lower]


def _column_pairs(named: dict[str, str], *, has_names: bool = False,
                  guessed: list[str] | None = None) -> str:
    """Pair only the outputs with their new names. Names inside WITH stay out. With
    `has_names`, the original names each column itself."""
    pairs = [f"its {key} is {name}" for key, name in named.items() if "." not in key]
    if not pairs:
        return ""
    if has_names:
        pairs_sentence = (" Each column with another name here is compared with the "
                          f"original's: {in_words(pairs)}.")
        if guessed:
            pair = singular_or_plural(len(guessed), "pair", "pairs")
            check = singular_or_plural(len(guessed), "it", "them")
            pairs_sentence += (f" compare guessed the {pair} for {in_words(guessed)} from the "
                               f"order of the columns, so check {check}.")
        return pairs_sentence
    return (" Each column the query gives no name is compared with the one named "
            f"for it, as your answers named them: {in_words(pairs)}.")


def original_table_heading_and_query(table: Table, original: str,
                                     pairs: ColumnPairs | None = None, *,
                                     has_names: bool = False) -> tuple[str, str]:
    """Read the original table's own column names, giving each the name the user chose. Quote
    a name that is a word of Hive's own."""
    dev = table._name
    named: dict[str, str] = {}
    if pairs is None:
        rows = _legacy_comparison_rows(dev, original)
    else:
        named = pairs.named
        rows = (f"Below, the Statement is {possessive(dev)} rows, "
                f"and the original {possessive(original)}."
                + _column_pairs(named, has_names=has_names, guessed=pairs.guessed))
        if pairs.left_out:
            was = singular_or_plural(len(pairs.left_out), "was", "were")
            rows += (f" The original's {in_words(pairs.left_out)} {was} not compared, as {dev} "
                     "has no such column.")
    heading = f"# {dev} against {original}\n\n{rows}"
    originals = {new: old for old, new in named.items()}
    names = []
    for column in all_columns(table):
        name = hive_text(Node("Column", name=column._name))
        if column._name in originals:
            old = hive_text(Node("Column", name=originals[column._name]))
            name = f"{old} AS {name}"
        names.append(name)
    return heading, f"SELECT {', '.join(names)} FROM {hive_text(table_node(original))}"


def _not_compared_text(why: str) -> str:
    """The result in a table's conversion/compare.md of a compare not sent, and why."""
    return (f"{NOT_COMPARED}{why}.\n"
            f"{CHECKED_AT}{unchecked.now().strftime(unchecked.TIME_SHOWN)}.\n")


# What a result in compare.md is headed by when it compared every row, and when it compared
# no Partition, having found none to compare on.
_EVERY_ROW = "Every row"
_NO_PARTITION = "No Partition compared"


def _compared_on(chosen: dict[str, object] | None, whole: bool) -> str:
    """What a result in compare.md is headed by: the Partition `chosen` names, every row when
    the table was compared `whole`, or that no Partition was compared."""
    if chosen:
        return partition_in_words(chosen)
    if whole:
        return _EVERY_ROW
    return _NO_PARTITION


def write_compare_md(path: Path, heading: str, result: ComparedRows, answered: list[str], *,
                     last_write: str = "") -> None:
    """Write a dev table's compare.md, `path`: its heading, a warning in plain words for
    each result that failed or wasn't compared, then each result it keeps, under the Partition
    each compared on, including the new result: those that failed first, then
    those not compared, then those that passed. `answered` names the Script tags its TAGS
    answers, which the warning of a failed result names."""
    previous = file_text(path)
    if last_write:
        # Two writes and compares can share a second. Keep the log entry with the report.
        marker = f"<!-- admin/log.csv {last_write} -->"
        heading += "\n\n" + marker
        if marker not in previous.splitlines():
            previous = ""
    kept = _results_kept(previous)
    kept[result.section] = result.text
    order = sorted(kept, key=lambda each: (_result_rank(kept[each]), each))
    blocks = [f"{RESULT_HEADING}{each}\n\n{kept[each]}" for each in order]
    warnings = _compare_warnings([kept[each] for each in order], answered)
    path.write_text("\n\n".join([heading, *warnings, *blocks]).rstrip("\n") + "\n",
                    encoding="utf-8")


def _result_rank(result: str) -> int:
    """Where a result of compare.md comes, by what it says: a fail first, then one not
    compared, then a pass."""
    for rank, status in enumerate((FAILED, NOT_COMPARED)):
        if result.startswith(status):
            return rank
    return 2


def _compare_warnings(results: list[str], answered: list[str]) -> list[str]:
    """The warnings at the top of a dev table's compare.md, in plain words: one when a result
    it keeps failed, naming the Script tags it answered, `answered`, as a likely reason, and
    one when a result wasn't compared. None when every result passed."""
    warnings = []
    failed = any(result.startswith(FAILED) for result in results)
    if failed:
        warning = ("Warning: the comparison failed. This does not block Promotion. Check "
                   "the first result before you decide whether to promote this table.")
        if answered:
            warning += (f" The original's last run may have used different values for the "
                        f"Script tags {in_words(answered)}.")
        warnings.append(warning)
    if any(result.startswith(NOT_COMPARED) for result in results):
        warnings.append("Warning: no rows were checked for the result marked Not compared. "
                        "Do what that result says, then run onboarding.compare again.")
    return warnings


def _results_kept(previous: str) -> dict[str, str]:
    """The results a dev table's report keeps for a new compare to sit beside, by
    the Partition each compared on: not one that compared no Partition, nor one from before
    8.2, which names no Partition."""
    kept = {}
    for compared_on, said in compare_results(previous).items():
        if compared_on in ("", _NO_PARTITION):
            continue
        if compared_times(said):
            kept[compared_on] = said
    return kept


def _key_checked(table: Table, query: Callable[[str], pd.DataFrame],
                 chosen: dict[str, object] | None) -> tuple[Verdict | None, str]:
    """check_key on a dev table, on the Partition `chosen` names, or every row when None: its
    Verdict, or None and what stopped it."""
    where = None
    if chosen:
        where = all_of(*[equals(getattr(table, column), value)
                         for column, value in chosen.items()])
    try:
        return check_key(table, query=query, where=where,
                         reads_all_partitions=bool(table._partitioned_by) and not chosen), ""
    # Whatever stops the check fails the table's compare, as it stops a compare.
    except Exception as error:  # noqa: BLE001
        return None, str(error).strip()


# What a compare's result and its report say, by whether it passed.
_PASSED_OR_FAILED = {True: "passed", False: "failed"}


def _compare_text(passed: bool, described: str, verdicts: list[Verdict], stopped: str) -> str:
    """One result of a table's conversion/compare.md: whether it passed and how it was
    compared, when, then each Verdict, its rows' and its Key's, and what stopped it, whole."""
    status = FAILED
    if passed:
        status = PASSED
    end = "."
    if described.endswith("."):
        end = ""
    lines = [f"{status}{described}{end}",
             f"{COMPARED_AT}{unchecked.now().strftime(unchecked.TIME_SHOWN)}.", ""]
    lines += [repr(verdict) for verdict in verdicts]
    if stopped:
        lines.append(stopped)
    return "\n".join(lines).rstrip("\n") + "\n"


def _partition_to_compare(query: Callable[[str], pd.DataFrame], table: Table,
                          original: str | None, given: dict[str, object] | None,
                          named: dict[str, str]) -> tuple[dict[str, object] | None, str]:
    """The Partition a dev table is compared on, and how it was chosen: the one `given`
    names, else the last SHOW PARTITIONS lists for both the dev table and its original, by
    their columns' own types; None, saying why, when they don't both hold it. The latest's
    names how many others both hold, which aren't compared. `named` holds each column the
    original names otherwise, with its name here. With no `original`, a table made from a query
    alone that each write inserts one Partition of, as a Pivot filter's "batch" answer has it
    (Toolbox 8.9), the dev table's own Partitions are read."""
    dev = table._name
    ours = _partitions_listed(query, dev, table, {})
    sides = [(dev, ours)]
    if original is not None:
        sides.append((original, _partitions_listed(query, original, table, named)))
    if given is not None:
        return _given_partition_to_compare(_typed_partition(given, table), sides)
    theirs = sides[-1][1]
    common = [partition for partition in ours if partition in theirs]
    if not common and original is None:
        return None, (f"no Partition in {dev} yet. Run onboarding.compare again once "
                      "the Dev table holds a Partition")
    if not common:
        return None, (f"no Partition in common: {possessive(dev)} last is {_last_of(ours)}, "
                      f"and {possessive(original)} {_last_of(sides[1][1])}")
    latest = common[-1]
    described = (f"compared on {partition_in_words(latest)}, the latest Partition "
                 f"{_holders(original, 'both hold', dev)}")
    others = len(common) - 1
    if others:
        described += (f"; {counted(others, 'other Partition')} "
                      f"{_holders(original, 'both tables hold', dev)} "
                      f"{singular_or_plural(others, 'was', 'were')} not compared")
    return latest, described


def _given_partition_to_compare(given: dict[str, object],
                                sides: list[tuple[str, list[dict[str, object]]]]
                                ) -> tuple[dict[str, object] | None, str]:
    """The original INSERT picks the Partition, sometimes through a Script tag Decision."""
    chosen = partition_in_words(given)
    lacking = [table for table, held in sides if not _holds(held, given)]
    if not lacking:
        return given, f"compared on {chosen}, as the original INSERT specifies"
    missing = f"{_NOT_HELD} {chosen} in {in_words(lacking)}"
    dev, ours = sides[0]
    retry = "Run onboarding.compare again when the Dev table holds that Partition"
    if not ours:
        return None, f"{missing}. {retry}"
    short = split_table_name(dev)[1]
    return None, (f"{missing}. {retry}. If a Script tag selects the Partition, you can "
                  f"set its Decision in {short}.py to match an existing Partition such as "
                  f"{_last_of(ours)}. Save the file, then run "
                  "onboarding.compare again")


def _holders(original: str | None, both: str, dev: str) -> str:
    """Who holds a Partition compared, as a compare's result says it: `both`, a dev table and
    its original; or, with no original, the dev table, `dev`, alone."""
    if original is None:
        return f"{dev} holds"
    return both


# What a compare's result says when the Partition you gave isn't held by both sides: it
# names them, and partition= is no longer to be said left out.
_NOT_HELD = "there is no Partition where"


def _holds(partitions: list[dict[str, object]], given: dict[str, object]) -> bool:
    """Whether one of a table's Partitions holds each value `given` names."""
    return any(given.items() <= partition.items() for partition in partitions)


def _partitions_listed(query: Callable[[str], pd.DataFrame], name: str, table: Table,
                       named: dict[str, str]) -> list[dict[str, object]]:
    """A table's Partitions as SHOW PARTITIONS lists them, through your query, such as
    dt=2026-09-24, in order: each value read as the type of `table`'s own column, whose name
    `named` gives for one the original names otherwise. A Partition of NULL is left out, as
    one value picks no NULL."""
    found = []
    for shown in query(show_partitions(name)).iloc[:, 0]:
        pairs = [pair.split("=", 1) for pair in str(shown).split("/")]
        values = {named.get(column, column): listed_text(value) for column, value in pairs}
        if HIVE_DEFAULT_PARTITION not in values.values():
            found.append(_typed_partition(values, table))
    return sorted(found, key=_partition_order)


def _typed_partition(values: dict[str, object], table: Table) -> dict[str, object]:
    """Each value of a Partition as its column's own type, in the table's order: 20260924 for
    an int column, which Hive orders as a number, not as text."""
    typed = {}
    for column in [*table._partitioned_by, *values]:
        if column in values:
            typed[column] = _typed_value(values[column], table._columns.get(column) or "")
    return typed


def _typed_value(value: object, kind: str) -> object:
    """Text as the value of a column of the type `kind`; as it is for text and dates, whose
    text sorts as they do, and where it can't be read."""
    if not isinstance(value, str):
        return value
    try:
        if kind.lower() in ("tinyint", "smallint", "int", "integer", "bigint"):
            return int(value)
        if kind.lower().startswith(("float", "double", "decimal")):
            return float(value)
    except ValueError:
        return value
    if kind.lower() == "boolean":
        return value.lower() == "true"
    return value


def _partition_order(partition: dict[str, object]) -> list[tuple[bool, object]]:
    """What orders a table's Partitions: each value, after any that couldn't be read as its
    column's number."""
    return [(not isinstance(value, str), value) for value in partition.values()]


def partition_in_words(partition: dict[str, object]) -> str:
    """A Partition as a result says it, such as dt = '2026-09-24' or day = 20260924."""
    return " and ".join(f"{column} = {_value_in_words(value)}"
                        for column, value in partition.items())


def _value_in_words(value: object) -> str:
    return f"'{value}'" if isinstance(value, str) else str(value)


def _last_of(partitions: list[dict[str, object]]) -> str:
    """The last Partition of a list, as SHOW PARTITIONS lists it, or that it holds none."""
    if not partitions:
        return "none: it holds no Partition"
    return "/".join(f"{column}={value}" for column, value in partitions[-1].items())
