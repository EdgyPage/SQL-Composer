"""A table compared with its original: the Partition to compare them on, the two queries, and
the results compare.md keeps.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from .. import unchecked
from ..comparisons import compare_with_original
from ..core.clauses import FROM, SELECT, statement
from ..core.conditions import all_of, equals
from ..core.describe import show_partitions
from ..core.shared import counted, in_words, possessive, singular_or_plural, split_table_name
from ..core.tables import Table, Verdict, all_columns, check_key, table_node
from ..core.trees import Node
from ..core.writing import hive_text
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


def compare_table_rows(table: Table, query: Callable[[str], pd.DataFrame], original: str | None,
                       hive: str, unfilled: str, partition: dict[str, object] | None
                       ) -> ComparedRows:
    """Compare a converted table with the rows of the original table or query, then check
    its Key."""
    dev = table._name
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
            chosen, described = _partition_to_compare(query, dev, original, partition)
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
                        _compare_text(passed, described, verdicts, stopped))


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


def columns_renamed(original: str, theirs: list[str], table: Table
                    ) -> tuple[dict[str, str], str]:
    """Each column of the original table, of those `theirs` lists, the Saved table names
    otherwise, with its name there: those only one of the two has, paired in order. Where the
    Saved table has one with none to pair, no pairs, and what to do. `theirs` is empty where
    nothing says the original's columns."""
    columns = list(table._columns)
    old = _only_in_the_first(theirs, columns)
    new = _only_in_the_first(columns, theirs)
    if not theirs or not new:
        return {}, ""
    if len(old) == len(new):
        return dict(zip(old, new, strict=True)), ""
    only_theirs = ""
    if old:
        only_theirs = f"only {original} has {in_words(old)}, and "
    file = f"{split_table_name(table._name)[1]}.py"
    return {}, (f"{only_theirs}only {table._name} has {in_words(new)}, so its columns don't "
                f"pair with the original's. In {file}, give the table the original's columns, "
                "then run onboarding.compare again")


def _only_in_the_first(columns: list[str], others: list[str]) -> list[str]:
    """The columns `others` lacks, whatever the case of a name, as Hive reads one."""
    lower = {column.lower() for column in others}
    return [column for column in columns if column.lower() not in lower]


def _column_pairs(named: dict[str, str], *, has_names: bool = False) -> str:
    """Pair only the outputs with their new names. Names inside WITH stay out. With
    `has_names`, the original names each column itself."""
    pairs = [f"its {key} is {name}" for key, name in named.items() if "." not in key]
    if not pairs:
        return ""
    if has_names:
        return (" Each column with another name here is compared with the original's: "
                f"{in_words(pairs)}.")
    return (" Each column the query gives no name is compared with the one named "
            f"for it, as your answers named them: {in_words(pairs)}.")


def original_table_heading_and_query(table: Table, original: str,
                                     named: dict[str, str] | None = None, *,
                                     has_names: bool = False) -> tuple[str, str]:
    """Read the original table's own column names, giving each the name the user chose. Quote
    a name that is a word of Hive's own."""
    dev = table._name
    if named is None:
        rows = _legacy_comparison_rows(dev, original)
    else:
        rows = (f"Below, the Statement is {possessive(dev)} rows, "
                f"and the original {possessive(original)}."
                + _column_pairs(named, has_names=has_names))
    heading = f"# {dev} against {original}\n\n{rows}"
    originals = {new: old for old, new in (named or {}).items()}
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
                        "Check the Decisions below and run onboarding.compare again.")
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


def _partition_to_compare(query: Callable[[str], pd.DataFrame], dev: str, original: str | None,
                          given: dict[str, object] | None
                          ) -> tuple[dict[str, object] | None, str]:
    """The Partition a dev table is compared on, and how it was chosen: the one `given`
    names, else the last SHOW PARTITIONS lists for both the dev table and its original; None,
    saying why, when they don't both hold it. The latest's names how many others both hold,
    which aren't compared. With no `original`, a table made from a query alone that each write
    inserts one Partition of, as a Pivot filter's "batch" answer has it (Toolbox 8.9), the dev
    table's own Partitions are read."""
    ours = _partitions_listed(query, dev)
    sides = [(dev, ours)]
    if original is not None:
        sides.append((original, _partitions_listed(query, original)))
    if given is not None:
        return _given_partition_to_compare(given, sides)
    common = sorted(set(ours) & set(sides[-1][1]))
    if not common and original is None:
        return None, (f"no Partition in {dev} yet. Run onboarding.compare again once "
                      "the Dev table holds a Partition")
    if not common:
        return None, (f"no Partition in common: {possessive(dev)} last is {_last_of(ours)}, "
                      f"and {possessive(original)} {_last_of(sides[1][1])}")
    latest = dict(pair.split("=", 1) for pair in common[-1].split("/"))
    described = (f"compared on {partition_in_words(latest)}, the latest Partition "
                 f"{_holders(original, 'both hold', dev)}")
    others = len(common) - 1
    if others:
        described += (f"; {counted(others, 'other Partition')} "
                      f"{_holders(original, 'both tables hold', dev)} "
                      f"{singular_or_plural(others, 'was', 'were')} not compared")
    return latest, described


def _given_partition_to_compare(given: dict[str, object], sides: list[tuple[str, list[str]]]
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


def _holds(partitions: list[str], given: dict[str, object]) -> bool:
    """Whether a table's Partitions, as SHOW PARTITIONS lists them, hold one with each value
    `given` names, such as dt=2026-09-24."""
    wanted = {f"{column}={value}" for column, value in given.items()}
    return any(wanted <= set(partition.split("/")) for partition in partitions)


def _partitions_listed(query: Callable[[str], pd.DataFrame], table: str) -> list[str]:
    """A table's Partitions as SHOW PARTITIONS lists them, through your query, such as
    dt=2026-09-24."""
    return [str(each) for each in query(show_partitions(table)).iloc[:, 0]]


def partition_in_words(partition: dict[str, object]) -> str:
    """A Partition as a result says it, such as dt = '2026-09-24'."""
    return " and ".join(f"{column} = '{value}'" for column, value in partition.items())


def _last_of(partitions: list[str]) -> str:
    """The last Partition of a list, or that it holds none."""
    if not partitions:
        return "none: it holds no Partition"
    return sorted(partitions)[-1]
