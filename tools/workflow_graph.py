"""Draw each Workflow (`sqlglot_composer/workflows.py`) as a graph, and count its hand steps.

Run it on `dev` after changing a Workflow's steps:

    python tools/workflow_graph.py

It writes `docs/workflows.md`: for each Workflow, a Mermaid diagram of its start materials, its
steps and what each makes, and how many steps of each kind it has. A fiddling step, a step done
by hand though the code knows the answer, is drawn in red. It stops, writing nothing, with a
list of each gap: a step that needs what neither the start materials nor an earlier step gives,
or an end artifact no step makes. A test holds the page to what this writes, and each
Workflow's fiddling to at most its count when Toolbox 8.0 began.

It also writes the charts a user reads on `main`, each a Mermaid chart, which GitHub and VS
Code draw and an LLM reads as text, beside the same steps as a numbered list: each Workflow's,
the program flow, the Toolbox's own path, and the Excel flow, from a workbook to prod. They go
between `<!-- chart: NAME -->` and `<!-- /chart -->` in the README template,
`docs/clean-branch-readme.md`, wherever it has those lines: never edit one by hand.
`steps_listed` gives a Workflow's numbered list alone, for a page with no room for its chart.
"""

from __future__ import annotations

import re
import sys
import textwrap
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "workflows.md"
README = ROOT / "docs" / "clean-branch-readme.md"
sys.path.insert(0, str(ROOT))

from sqlglot_composer import workflows  # noqa: E402
from sqlglot_composer.workflows import KINDS, Workflow  # noqa: E402

# How a step of each kind is drawn: its node's brackets, its class's name, and the class's
# colours.
DRAWN = {
    workflows.FILE_STEP: ("[", "]", "files_only", "fill:#e3f2e1,stroke:#4a8a3f"),
    workflows.PERMISSION: ("[[", "]]", "warehouse_call", "fill:#e1ecf7,stroke:#3f6a9a"),
    workflows.DECISION: ("{", "}", "your_decision", "fill:#fbf1d6,stroke:#a8842a"),
    workflows.FIDDLING: (">", "]", "by_hand", "fill:#f8d7d5,stroke:#b03a30"),
}
THING_STYLE = "    classDef thing fill:#ffffff,stroke:#888888"
HEADING = """# Workflows

What a Project goes through to reach each end goal, drawn from `sqlglot_composer/workflows.py`
by `tools/workflow_graph.py`. **To change this page, change `workflows.py` and run the tool,
which writes the page again.**

## Terms

- **Workflow**: an ordered list of steps that takes a Project from its start materials, what
  the user brings, to one end goal.
- **Start materials** ("Starts from"): what the first steps need. **End artifacts** ("Ends
  with"): what the last steps make.
- A box with round corners is something a step needs or makes.
- Each step is drawn by its kind:
  - a **file step** (green), which touches only files, or only prints, never the
    Warehouse: a Project action, or show_hive;
  - a **permission** (blue, double-edged), a call to the Warehouse the user makes on purpose;
  - a **decision** (yellow, a diamond), which needs the user's judgement;
  - **fiddling** (red, a flag), a step done by hand though the code knows the answer.

Toolbox 8.0 takes each Workflow's fiddling to nothing.

Each Workflow notebook connects at its top: its setup cell's `connect(...)` line gives
warehouse.py the connection its permission steps send through, and until it is filled in,
their `query` and `execute` refuse. A step that only touches files runs without it.

A **Scheduled run** is not a Workflow: it is a notebook of its own in `scheduled_runs/`, which
an outside scheduler runs top to bottom, with no decision to wait on. The schedule Workflow
makes that notebook, with `project.new_scheduled_run(NAME)`. Its Days cell lists the Run days,
`days_between(first_day, last_day)`, and its Loop cell takes each as today in turn: in
`with log.day(day):`, `project.build_run(statements)` adds the write of each table its
Statements read, in lineage order, and `built.run(query, execute)` sends them. Each Run day is
a line of the run's Run log, `run_log.csv` beside the notebook, which `log = run_log()` keeps,
and `log.done()` prints the days that failed, to run again. The README's Scheduled runs
section, and the how-to "Schedule a run", walk through one.
"""


# The Toolbox's own path, from a Table reference to the warehouse: a chart and its steps.
PROGRAM_FLOW = ("""flowchart TD
    reference("Table reference: references/db__table.py")
    clauses["Clause functions: SELECT, FROM, WHERE, JOIN_ON and the rest"]
    statement["statement(...): a Statement"]
    guards{"Guards and Load limits check it as it is built"}
    refusal("a refusal: what happened, why, the usual fix, the opt-out")
    hive["to_hive(s) or show_hive(s): its Hive"]
    read[["run_query(s, query): its rows, through warehouse.py"]]
    change[["run_execute(s, execute): a change, through warehouse.py"]]
    conversion["project.convert: someone else's Hive"]
    notebook["a Saved table's notebook: create() and write()"]
    tables[["project.run_tables: each write(), in order"]]
    reference --> clauses --> statement --> guards
    guards -->|"refused"| refusal
    guards --> hive
    hive --> read
    hive --> change
    conversion --> notebook --> statement
    notebook --> tables --> change""",
                [("A Table reference describes a table you read or write",
                  "references/db__table.py"),
                 ("Clause functions build a Statement, in the order SQL writes them",
                  "statement(SELECT(...), FROM(...), WHERE(...))"),
                 ("Guards and Load limits check it as it is built; a refusal says what "
                  "happened, why, the usual fix and the opt-out", ""),
                 ("to_hive or show_hive gives its Hive", "show_hive(s)"),
                 ("run_query sends a read through your query, run_execute a change through "
                  "your execute, both in warehouse.py",
                  "run_query(s, query)\nrun_execute(s, execute)"),
                 ("A Saved table's notebook builds its create() and write() the same way; "
                  "project.convert writes one from someone else's Hive, and "
                  "project.run_tables runs each write() in order",
                  "project.run_tables(execute=execute)")])
# From an Excel workbook to prod: a chart and its steps, both ways into convert, the workbook
# itself or the Hive Copilot writes from it (Toolbox 8.9).
EXCEL_FLOW = ("""flowchart TD
    workbook("your workbook as it is: data and formulas in Tables, a Power Query, a PivotTable")
    code["the workbook itself in FILES: convert reads it in code"]
    copilot{{"Copilot, given files 15, 11 and 12, and 23, 20 and 24 as it needs: its Hive"}}
    scripts("its Hive, each name in angle brackets filled in, saved as .hql files")
    convert["the convert Workflow: project.convert(NAME, files=FILES), one batch"]
    check[["the Workbook check: each table's Hive over the workbook's own Tables"]]
    decisions{"each table's Decisions: its name, each source's table, each Pivot filter"}
    dev[["each table created and written in dev"]]
    compare[["project.compare_batch: each against its query"]]
    promote["project.promote: each copied to prod"]
    prod[["each created and written in prod"]]
    workbook --> code --> convert
    workbook --> copilot --> scripts --> convert
    convert --> check --> decisions --> dev --> compare --> promote --> prod""",
              [("Take your workbook as it is: your data and each formula in an Excel Table, "
                "and any Power Query and PivotTable reading them. Any workbook converts so; "
                "copilot/formula_workbook.xlsx is a template for laying one out from scratch, "
                "and you needn't use it", ""),
               ("Save it in admin/workflows/convert/, beside the convert notebook, and give it "
                "to convert in FILES: convert reads the workbook itself, each calculation "
                "that nothing else in it reads becoming a Saved table, a PivotTable one table "
                "of its rows, its totals left out",
                'project.convert("budget", files=["budget.xlsx"], query=query, '
                'database="sales")'),
               ("Or give Copilot files 15, 11 and 12 with the workbook's text, and 23 for "
                "a total, 20 for a PivotTable and 24 for its filter, as "
                "copilot/00_start_here.txt's Index says: it writes a Hive query for each "
                "final; fill in each name it writes in angle brackets, "
                "save each query as a .hql file named for the table it becomes, and convert "
                "them beside the workbook as one batch, each query standing for its final",
                'project.convert("budget", files=["budget.xlsx", "region_budgets.hql"], '
                "query=query)"),
               ("Read the Workbook check, in convert's report and the batch's batch.md: each "
                "table's Hive, run on this computer over the workbook's own Tables, against "
                "the values the workbook shows", ""),
               ("Answer each table's Decisions, a PivotTable's name, the warehouse table "
                "each Table stands for, proposed from its name, and each Pivot filter among "
                "them, then create and write each in dev, as the Workflow's steps say", ""),
               ("Compare each with its query, the Hive it was converted from",
                'project.compare_batch("budget", query=query)'),
               ("Promote them, and create and write each in prod, through the promote Workflow",
                "project.promote([...])")])


def steps_listed(workflow: Workflow) -> list[str]:
    """A Workflow's steps as a numbered list: each its name, its kind in words, and its call
    on the lines after it, indented."""
    return _listed([(f"{step.name} (it {workflows.step_said(workflow, step)})", step.call)
                    for step in workflow.steps])


def _listed(steps: list[tuple[str, str]]) -> list[str]:
    """Steps as a numbered list, each a sentence and the call, if any, indented under it."""
    lines = []
    for number, (said, call) in enumerate(steps, 1):
        lines += textwrap.wrap(f"{number}. {said}.", width=96, subsequent_indent="   ",
                               break_long_words=False, break_on_hyphens=False)
        if call:
            # A blank line first, so Markdown shows the call as code, its lines kept.
            lines += ["", *[f"       {line}" for line in call.split("\n")], ""]
    return lines


def chart(name: str) -> list[str]:
    """The chart a user reads, by its name: a Workflow's, program_flow or excel: its Mermaid
    text in a fenced block, then the same steps as a numbered list."""
    if name == "program_flow":
        mermaid, steps = PROGRAM_FLOW
        return ["```mermaid", mermaid, "```", "", *_listed(steps)]
    if name == "excel":
        mermaid, steps = EXCEL_FLOW
        return ["```mermaid", mermaid, "```", "", *_listed(steps)]
    workflow = next(each for each in workflows.WORKFLOWS if each.name == name)
    return [*diagram(workflow, with_calls=False), "", *steps_listed(workflow)]


def with_charts(text: str) -> str:
    """A page's text with each chart between its markers written again, as this draws it."""
    pieces, at = [], 0
    for found in re.finditer(r"<!-- chart: (\w+) -->\n(.*?)<!-- /chart -->", text, re.DOTALL):
        pieces += [text[at:found.start(2)], "\n".join(chart(found.group(1))), "\n"]
        at = found.end(2)
    return "".join(pieces) + text[at:]


def label(text: str) -> str:
    """Text as a Mermaid label holds it: in double quotes, its own quotes and hashes written as
    Mermaid's codes for them."""
    return '"' + text.replace("#", "#35;").replace('"', "#quot;") + '"'


def kind_counts(workflow: Workflow) -> Counter[str]:
    """How many steps of each kind a Workflow has."""
    return Counter(step.kind for step in workflow.steps)


def gaps(workflow: Workflow) -> list[str]:
    """Each step's need that neither the start materials nor an earlier step gives, and each end
    artifact no step makes."""
    available = set(workflow.start_materials)
    gap_lines = []
    for step in workflow.steps:
        for need in step.needs:
            if need not in available:
                gap_lines.append(f"{workflow.name}: {step.name!r} needs {need!r}, which "
                                 "nothing gives")
        available |= set(step.makes)
    for artifact in workflow.end_artifacts:
        if artifact not in available:
            gap_lines.append(f"{workflow.name}: no step makes {artifact!r}")
    return gap_lines


def diagram(workflow: Workflow, with_calls: bool = True) -> list[str]:
    """A Workflow as a Mermaid flowchart's lines: each thing a node, each step a node of its
    kind, named with its call `with_calls`, an arrow from each thing a step needs and to each
    thing it makes."""
    things: dict[str, str] = {}

    def thing_id(text: str) -> str:
        if text not in things:
            things[text] = f"t{len(things)}"
        return things[text]

    nodes, edges = [], []
    for number, step in enumerate(workflow.steps):
        opening, closing, kind_class, _ = DRAWN[step.kind]
        step_id = f"s{number}"
        text = f"{number + 1}. {step.name}"
        if step.call and with_calls:
            text += f": {step.call}"
        nodes.append(f"    {step_id}{opening}{label(text)}{closing}:::{kind_class}")
        edges += [f"    {thing_id(need)} --> {step_id}" for need in step.needs]
        edges += [f"    {step_id} --> {thing_id(made)}" for made in step.makes]
    things_drawn = [f"    {thing}({label(text)}):::thing" for text, thing in things.items()]
    kinds = {step.kind for step in workflow.steps}
    styles = [f"    classDef {DRAWN[kind][2]} {DRAWN[kind][3]}"
              for kind in KINDS if kind in kinds]
    return ["```mermaid", "flowchart TD", *nodes, *things_drawn, *edges, *styles, THING_STYLE,
            "```"]


def section(workflow: Workflow) -> list[str]:
    """One Workflow's part of the page: its counts, its start and end, and its diagram."""
    counted = kind_counts(workflow)
    counts = ", ".join(f"{counted[kind]} {kind}" for kind in KINDS)
    return [f"## {workflow.name}", "",
            f"Steps: {counts}.", "",
            f"Starts from: {', '.join(workflow.start_materials)}.", "",
            f"Ends with: {', '.join(workflow.end_artifacts)}.", "",
            *diagram(workflow), ""]


def page_text() -> str:
    """docs/workflows.md, as this writes it."""
    lines = [HEADING]
    for workflow in workflows.WORKFLOWS:
        lines += section(workflow)
    return "\n".join(lines)


def main() -> int:
    """Write the page, unless it holds what this writes already; stop, writing nothing, on a
    gap."""
    gap_lines = []
    for workflow in workflows.WORKFLOWS:
        gap_lines += gaps(workflow)
        counted = kind_counts(workflow)
        print(f"{workflow.name}: {counted[workflows.FIDDLING]} fiddling of "
              f"{len(workflow.steps)} steps")
    for gap in gap_lines:
        print(f"Gap: {gap}")
    if gap_lines:
        return 1
    readme = README.read_text(encoding="utf-8")
    for path, text in ((PAGE, page_text()), (README, with_charts(readme))):
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"Wrote {path.relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
