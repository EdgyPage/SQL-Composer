"""Write the Copilot files, `copilot/*.txt`, from their sources in `tools/copilot_sources/`.

Run it on `dev` after changing a source, a public name's signature or the version:

    python tools/copilot_files.py

A test fails while a committed file differs from what this writes.

A user loads one Copilot file into Microsoft Copilot's web chat before asking it for Toolbox
code: one file for each objective, such as building a Statement or converting Hive, and
`00_start_here.txt`, which says which to load. For an Excel workbook they load three:
`15_excel_workbook_steps.txt` with `11_excel_formula_workbooks.txt` and
`12_excel_power_query.txt`, which write Hive, no Toolbox code; and `23_excel_totals.txt` for
a total, `20_excel_pivot_tables.txt` for a PivotTable and `24_excel_pivot_filters.txt` for
its Pivot filters. Each file keeps to 9,000 characters, so it goes to Copilot in one message,
as `copilot/count_characters.py` counts them, spaces and line breaks included; this refuses
to write one that doesn't.

A source is the file's text, with eight kinds of placeholder, each on a line of its own:

- `{version}`: the Toolbox's name and version, from its version.txt;
- `{always}`: the block each objective file holds, `tools/copilot_sources/_always.txt`, all
  but the Excel files (11, 12, 15, 20, 23, 24), which write Hive, not Toolbox code;
- `{lean}`: rule A11, Hive that stays small (Toolbox 8.9, ticket 17),
  `tools/copilot_sources/_lean.txt`, after `{always}` in each objective file it fits; a file
  with no room for it writes its own shorter A11 there instead, as 03 and 05 do;
- `{outside_the_toolbox}`: rule A12, Copilot says when a step is outside what the Toolbox does
  and marks whose each step is (Toolbox 8.11, ticket 11; 9's words since ticket 32 of 9's
  build), `tools/copilot_sources/_outside_the_toolbox.txt`, after A11 in each file holding
  `{always}`;
- `{convertible}`: the Convertible Hive section, its four rules and its Self-check line
  (Toolbox 8.12, ticket 04), `tools/copilot_sources/_convertible.txt`, before the Self-check
  in each file that writes Hive: 10, 11, 12, 15, 20, 23 and 24;
- `{steering}`: three named rules, Only what's asked, Brief and Keeps what worked, that steer
  what Copilot hands back (Toolbox 8.12, ticket 05), `tools/copilot_sources/_steering.txt`,
  at the end of `_always.txt`, so each file holding `{always}` holds them, and in a Rules or
  Always section of every other file but 00;
- `{names: SELECT, FROM, admin.drop_partitions, ...}`: a list of those names, each with its
  signature as the Toolbox defines it, so a file never names a function that isn't there or
  calls one with arguments it doesn't take;
- `{functions: formulas}`, by a name of FUNCTION_LISTS: the Excel, Power Query or PivotTable
  functions the workbook's conversion takes, each with its Hive where the conversion's own
  tables hold it (Toolbox 9, ticket 32), so an Excel file, 11, 12, 15 or 20 to 24, always
  lists what the conversion does.
"""

from __future__ import annotations

import inspect
import re
import sys
import textwrap
from collections.abc import Callable, Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "copilot")]

import count_characters  # noqa: E402
import formula_workbook  # noqa: E402
import formula_workbook_examples  # noqa: E402
import merge_copilot_files  # noqa: E402
import toolbox_registry  # noqa: E402

import sqlglot_composer  # noqa: E402
from sqlglot_composer import admin  # noqa: E402
from sqlglot_composer.sql_builder.core.shared import in_words  # noqa: E402
from sqlglot_composer.sql_builder.workbooks import (formulas, pivot_hive, power_query, totals)  # noqa: E402

SOURCES = ROOT / "tools" / "copilot_sources"
COPILOT = ROOT / "copilot"
ALWAYS = SOURCES / "_always.txt"
LEAN = SOURCES / "_lean.txt"
OUTSIDE_THE_TOOLBOX = SOURCES / "_outside_the_toolbox.txt"
CONVERTIBLE = SOURCES / "_convertible.txt"
STEERING = SOURCES / "_steering.txt"
NAMES = re.compile(r"^\{names: ([^}]*)\}$", re.MULTILINE)
FUNCTIONS = re.compile(r"^\{functions: (\w+)\}$", re.MULTILINE)
# What rule_ids reads: a rule's line, a Patterns table's row and the header of a table whose
# rows point at rules; and a Worked pattern's heading.
RULE_LINE = re.compile(r"^- \*\*([A-Z]+\d+)\*\* ", re.MULTILINE)
PATTERN_ROW = re.compile(r"^\| ([A-Z]+\d+) \|", re.MULTILINE)
POINTING_TABLE = re.compile(r"^\| ID \|.*\| Rules \|$", re.MULTILINE)
WORKED_PATTERN = re.compile(r"^### ([A-Z]+\d+): ", re.MULTILINE)


class CopilotFileRefused(Exception):
    """A source that can't be written as a Copilot file: a name the Toolbox doesn't have, or a
    file over the limit."""


# The modules a {names: ...} list may name from, by the name a file writes before the dot.
MODULES = {"": sqlglot_composer, "admin": admin}
# The catch-all a Toolbox function keeps for arguments it no longer takes, to say what replaced
# them: no file lists it.
REPLACED_ARGUMENTS = "removed"
# The widest line a {functions: ...} list is wrapped to.
LIST_WIDTH = 92


def named(name: str) -> object:
    """The Toolbox's object a name in a {names: ...} list stands for, such as
    admin.drop_partitions."""
    module, _, attribute = name.rpartition(".")
    owner = MODULES.get(module)
    if owner is None or attribute not in owner.__all__:
        raise CopilotFileRefused(f"{name} isn't a public name of the Toolbox.")
    return getattr(owner, attribute)


def signature(name: str) -> str:
    """A name as a Copilot file lists it: its arguments and their defaults, without types."""
    found = named(name)
    if inspect.isclass(found) and found.__init__ is object.__init__:
        return name
    try:
        parameters = inspect.signature(found).parameters.values()
    except (TypeError, ValueError):
        return name
    shown, keyword_only = [], False
    for parameter in parameters:
        replaced = (parameter.kind is parameter.VAR_KEYWORD
                    and parameter.name == REPLACED_ARGUMENTS)
        if parameter.name.startswith("_") or replaced:
            continue
        if parameter.kind is parameter.KEYWORD_ONLY and not keyword_only:
            shown.append("*")
            keyword_only = True
        text = parameter.name
        if parameter.kind is parameter.VAR_POSITIONAL:
            text, keyword_only = f"*{parameter.name}", True
        elif parameter.kind is parameter.VAR_KEYWORD:
            text = f"**{parameter.name}"
        elif parameter.default is not parameter.empty:
            text += f"={parameter.default!r}"
        shown.append(text)
    return f"{name}({', '.join(shown)})"


def names_block(names: str) -> str:
    """The lines a {names: ...} placeholder becomes."""
    return "\n".join(f"- {signature(name.strip())}" for name in names.split(",")
                     if name.strip())


def block(path: Path) -> str:
    """A shared block's text, as a placeholder becomes it: ALWAYS, LEAN and the others. A
    `{steering}` in it, as ALWAYS ends with, is filled in, so ALWAYS's text holds the rules."""
    return _with_steering(path.read_text(encoding="utf-8").strip())


def _with_steering(text: str) -> str:
    """The text with each `{steering}` in it filled in with the STEERING block's rules."""
    return text.replace("{steering}", STEERING.read_text(encoding="utf-8").strip())


def rendered(source: str) -> str:
    """A Copilot file's text, its placeholders filled in."""
    version = f"{toolbox_registry.PRODUCT} {sqlglot_composer.TOOLBOX_VERSION}"
    text = source.replace("{version}", version)
    text = text.replace("{always}", block(ALWAYS))
    text = text.replace("{lean}", block(LEAN))
    text = text.replace("{outside_the_toolbox}", block(OUTSIDE_THE_TOOLBOX))
    text = text.replace("{convertible}", block(CONVERTIBLE))
    text = _with_steering(text)
    text = FUNCTIONS.sub(_functions_of, text)
    return NAMES.sub(_names_block_of, text)


def _names_block_of(placeholder: re.Match[str]) -> str:
    """The lines a {names: ...} placeholder, as NAMES finds it, becomes."""
    return names_block(placeholder.group(1))


def _functions_of(placeholder: re.Match[str]) -> str:
    """The lines a {functions: ...} placeholder, as FUNCTIONS finds it, becomes: its list,
    wrapped, as part of the rule or term above it."""
    listed = FUNCTION_LISTS.get(placeholder.group(1))
    if listed is None:
        raise CopilotFileRefused(f"{placeholder.group(0)}: no list of that name in "
                                 "FUNCTION_LISTS.")
    return "\n".join(textwrap.fill(line, width=LIST_WIDTH, initial_indent="  ",
                                   subsequent_indent="  ", break_long_words=False,
                                   break_on_hyphens=False)
                     for line in listed().splitlines())


def _by_hive(functions: Iterable[tuple[str, str]]) -> str:
    """(function, its Hive) pairs as a list, the functions of one Hive together: "Sum SUM,
    Count and Count Numbers COUNT"."""
    names: dict[str, list[str]] = {}
    for name, hive in functions:
        names.setdefault(hive, []).append(name)
    return ", ".join(f"{in_words(same)} {hive}" for hive, same in names.items())


def _formulas_listed() -> str:
    """File 11's functions: those Hive has too, by its name for each, then those a rule of the
    file writes."""
    twins = dict(sorted(formulas.SAME_IN_HIVE.items()))
    same = [name for name, twin in twins.items() if twin.name == name]
    renamed = [(name, twin.name) for name, twin in twins.items() if twin.name != name]
    ruled = sorted(name for name in formulas.FUNCTIONS if name not in twins)
    return (f"Same: {', '.join(same)}. Renamed: {_by_hive(renamed)}. By a rule: "
            f"{', '.join(ruled)}.")


def _without_module(name: str) -> str:
    """An M function without what is before its dot: RowCount for Table.RowCount."""
    return name.rpartition(".")[2]


def _argument_letter(number: re.Match[str]) -> str:
    """The letter that stands for an M function's argument, found by its number: a for p0."""
    return "abcdefgh"[int(number.group(1))]


def _m_twin(name: str, forms: tuple[str, ...]) -> str:
    """An M function and its Hive, of the most arguments it takes: "Text.Upper UPPER" where
    Hive takes the same ones in the same order, else "Text.Start(a, b): SUBSTR(a, 1, b)"."""
    hive = forms[-1]
    count = len(set(re.findall(r"\bp\d\b", hive)))
    arguments = ", ".join("abcdefgh"[:count])
    hive = re.sub(r"\bp(\d)\b", _argument_letter, hive)
    function = hive.partition("(")[0]
    if hive == f"{function}({arguments})":
        return f"{name} {function}"
    return f"{name}({arguments}): {hive}"


def _ifs_forms_listed() -> str:
    """The functions that total only the rows matching their criteria, by name."""
    return ", ".join(formulas.IFS_FORMS) + "."


def _power_query_listed() -> str:
    """File 12's functions, a line for each sort: the steps, each a function of Table; the kinds
    of its NestedJoin; those of a row's values, each with its Hive; the tests of a text, each
    with its LIKE; and the aggregates of a Table.Group."""
    # SQL Builder's own step is no function of Excel's, so no Copilot writes it.
    steps = ", ".join(sorted(_without_module(name) for name in power_query.TABLE_STEPS
                             if name != power_query.AS_WRITTEN))
    twins = "; ".join(_m_twin(name, forms)
                      for name, forms in sorted(power_query.M_TWINS.items()))
    likes = "; ".join(f'{name}(c, "x"): c LIKE \'{before}x{after}\'' for name, (before, after)
                      in power_query.LIKE_PATTERNS.items())
    aggregates = _by_hive(power_query.LIST_AGGREGATES.items())
    return "\n".join((f"Of Table: {steps}.",
                      f"By JoinKind: {', '.join(power_query.JOIN_KINDS)}.",
                      f"By its Hive: {twins}; {likes}.",
                      f"In Table.Group: {aggregates}."))


def _pivot_values_listed() -> str:
    """File 20's Values, each with its Hive aggregate, a variance as its deviation squared."""
    squared = [(name, f"POWER({deviation}(x), 2)")
               for name, deviation in sorted(pivot_hive.SQUARED.items())]
    return _by_hive([*sorted(pivot_hive.AGGREGATES.items()), *squared]) + "."


def _pivot_filters_listed() -> str:
    """The kinds of Pivot filter the conversion reads, by name."""
    return ", ".join(pivot_hive.FILTER_RULES) + "."


def _pivot_filter_rules_listed() -> str:
    """The kinds of Pivot filter the conversion reads, each with its rule."""
    rules = [f"{kind} {rule}" for kind, rule in pivot_hive.FILTER_RULES.items()]
    return ", ".join(rules) + "."


# The Toolbox's function for each aggregate that totals a pivot's Value over its rows.
TOOLBOX_TOTALS = {"SUM": "sum_of", "MAX": "max_of", "MIN": "min_of"}


def _pivot_totals_listed() -> str:
    """File 21's Values that add up over a converted pivot's rows, each with the Toolbox's
    function that totals it."""
    return _by_hive((name, f"`{TOOLBOX_TOTALS[hive]}`") for name, hive
                    in pivot_hive.OVER_THE_ROWS.items()) + "."


def _whole_columns_listed() -> str:
    """File 23's functions of a whole column, each with its Hive aggregate; the one of several
    columns, which has none of its own, by name."""
    aggregates = formulas.EXCEL_AGGREGATES
    functions = sorted(totals.WHOLE_COLUMN_FUNCTIONS)
    listed = _by_hive((name, aggregates[name]) for name in functions if name in aggregates)
    products = [name for name in functions if name not in aggregates]
    return listed + (f"; of a product, {in_words(products)}." if products else ".")


# The lists a {functions: NAME} placeholder names, each read from the workbook conversion's
# tables when the file is written, most in the order of the alphabet, so a table put in another
# order changes no file.
FUNCTION_LISTS: dict[str, Callable[[], str]] = {
    "formulas": _formulas_listed,
    "ifs_forms": _ifs_forms_listed,
    "power_query": _power_query_listed,
    "pivot_values": _pivot_values_listed,
    "pivot_totals": _pivot_totals_listed,
    "pivot_filters": _pivot_filters_listed,
    "pivot_filter_rules": _pivot_filter_rules_listed,
    "whole_columns": _whole_columns_listed,
}


def rule_ids(text: str) -> list[str]:
    """The rule IDs a Copilot file holds, in its order: each `- **ID** ` line under a heading
    starting `## Rules`, and each row of a Patterns table that gives a role, as file 15's do,
    rather than pointing at rules (a table whose last column is headed `Rules`)."""
    ids = []
    for section in re.split(r"^(?=## )", text, flags=re.MULTILINE):
        if section.startswith("## Rules"):
            ids += RULE_LINE.findall(section)
        elif section.startswith("## Patterns") and not POINTING_TABLE.search(section):
            ids += PATTERN_ROW.findall(section)
    return ids


def worked_pattern_ids(text: str) -> list[str]:
    """The IDs of a Copilot file's Worked patterns, each a `### W1: ...` heading."""
    return WORKED_PATTERN.findall(text)


def copilot_files() -> dict[str, str]:
    """Each Copilot file, by its name, as this writes it; refused if one is over the limit."""
    files = {}
    for source in sorted(SOURCES.glob("[0-9][0-9]_*.txt")):
        text = rendered(source.read_text(encoding="utf-8"))
        most = max(count_characters.characters(text),
                   count_characters.characters_on_windows(text))
        if most > count_characters.LIMIT:
            raise CopilotFileRefused(
                f"{source.name} comes to {most:,} characters, over the "
                f"{count_characters.LIMIT:,} each Copilot file keeps to: shorten its "
                "source.")
        files[source.name] = text
    return files


def main() -> int:
    """Write every Copilot file into copilot/, the document that merges them, the empty
    Formula workbook and the examples of it filled in."""
    files = copilot_files()
    for name, text in files.items():
        (COPILOT / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {len(files)} Copilot files in copilot/.")
    merge_copilot_files.main()
    status = formula_workbook.main()
    if status != 0:
        return status
    return formula_workbook_examples.main()


if __name__ == "__main__":
    sys.exit(main())
