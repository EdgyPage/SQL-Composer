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
  but the Excel files (11, 12, 15, 20, 23, 24), which write Hive, not Toolbox code, and 13,
  which gives steps and leaves each step's code to its own file;
- `{lean}`: rule A11, Hive that stays small (Toolbox 8.9, ticket 17),
  `tools/copilot_sources/_lean.txt`, after `{always}` in each objective file it fits; a file
  with no room for it writes its own shorter A11 there instead, as 03 and 05 do;
- `{off_the_workflow}`: rule A12, Copilot says when it leaves the Workflow and marks whose
  each step is (Toolbox 8.11, ticket 11), `tools/copilot_sources/_off_the_workflow.txt`,
  after A11 in each file holding `{always}`, and in the Rules of the Workflow files 13, 14
  and 16, which hold no `{always}`;
- `{convertible}`: the Convertible Hive section, its four rules and its Self-check line
  (Toolbox 8.12, ticket 04), `tools/copilot_sources/_convertible.txt`, before the Self-check
  in each file that writes Hive: 10, 11, 12, 15, 20, 23 and 24;
- `{steering}`: three named rules, Only what's asked, Brief and Keeps what worked, that steer
  what Copilot hands back (Toolbox 8.12, ticket 05), `tools/copilot_sources/_steering.txt`,
  at the end of `_always.txt`, so each file holding `{always}` holds them, and in a Rules or
  Always section of every other file but 00;
- `{names: SELECT, FROM, project.convert, ...}`: a list of those names, each with its
  signature as the Toolbox defines it, so a file never names a function that isn't there or
  calls one with arguments it doesn't take;
- `{workflow: convert}`: a Workflow's steps as a numbered list, each its kind and its call,
  as `tools/workflow_graph.py` lists them from `sqlglot_composer/workflows.py`, so a file's
  steps are always the ones its notebook runs.
"""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "copilot")]

import count_characters  # noqa: E402
import formula_workbook  # noqa: E402
import formula_workbook_examples  # noqa: E402
import merge_copilot_files  # noqa: E402
import toolbox_registry  # noqa: E402
import workflow_graph  # noqa: E402

import sqlglot_composer  # noqa: E402
from sqlglot_composer import admin, project  # noqa: E402

SOURCES = ROOT / "tools" / "copilot_sources"
COPILOT = ROOT / "copilot"
ALWAYS = SOURCES / "_always.txt"
LEAN = SOURCES / "_lean.txt"
OFF_THE_WORKFLOW = SOURCES / "_off_the_workflow.txt"
CONVERTIBLE = SOURCES / "_convertible.txt"
STEERING = SOURCES / "_steering.txt"
NAMES = re.compile(r"^\{names: ([^}]*)\}$", re.MULTILINE)
WORKFLOW = re.compile(r"^\{workflow: (\w+)\}$", re.MULTILINE)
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
MODULES = {"": sqlglot_composer, "project": project, "admin": admin}
# The catch-all a Toolbox function keeps for arguments it no longer takes, to say what replaced
# them: no file lists it.
REPLACED_ARGUMENTS = "removed"


def named(name: str) -> object:
    """The Toolbox's object a name in a {names: ...} list stands for, such as
    project.convert."""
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
    text = text.replace("{off_the_workflow}", block(OFF_THE_WORKFLOW))
    text = text.replace("{convertible}", block(CONVERTIBLE))
    text = _with_steering(text)
    text = WORKFLOW.sub(_steps_of, text)
    return NAMES.sub(_names_block_of, text)


def _steps_of(placeholder: re.Match[str]) -> str:
    """The lines a {workflow: NAME} placeholder, as WORKFLOW finds it, becomes."""
    workflow = next(each for each in workflow_graph.workflows.WORKFLOWS
                    if each.name == placeholder.group(1))
    return "\n".join(workflow_graph.steps_listed(workflow))


def _names_block_of(placeholder: re.Match[str]) -> str:
    """The lines a {names: ...} placeholder, as NAMES finds it, becomes."""
    return names_block(placeholder.group(1))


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
