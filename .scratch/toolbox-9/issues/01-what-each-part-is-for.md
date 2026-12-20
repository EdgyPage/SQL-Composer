# What each part of the Toolbox is for, and what it costs

Type: research
Status: resolved
Blocked by: -
Findings: branch `research/toolbox-9-01`, `.scratch/toolbox-9/research/01-what-each-part-is-for.md`

## Question

For every part of the Toolbox, each file of `sqlglot_composer/`, each Workflow, each kind of
file a Project holds (Table reference, Table notebook, `.hql`, Building blocks, admin records,
lineage state, Decisions, compare, OVERWRITE, run_values.json and the rest), and each Project
action: what problem does it solve, which ADR or ticket brought it in and why, how often does
the user meet it in a day's work, and what does it cost (lines, files a user touches, steps,
refusals, bugs it has had)? Which parts exist only to serve another part? Which parts did
Copilot's role bring in (Convertible Hive, steering)?

Deliver a table, part by part, with a column "needed if the builder writes the logic and a
Scheduled run loops by default" (yes, no, smaller), and the parts most costly for what they
give. Read `CONTEXT.md`, `docs/adr/`, `CHANGES.md` and the maps under `.scratch/`; size by
`wc -l` and the Example projects. No decision: tickets 04, 07 and 08 decide.

## Answer

Researched 2026-12-19 (a subagent, from the repo and its history; fix counts from `git log
--grep`, rough).

Costliest for what they give:

1. **`run_values.json`** (`record_run_values`): only so a converted table's compare can refill
   its values; runs after every write's `execute`; the five-hour bug. Not needed.
2. **`project.py`**: 12,887 lines, 577 functions, 115 of 257 commits fix-like; about 5,600
   lines serve the Conversion, its compare and Decisions.
3. **The Conversion**: about 12,000 lines in all (`converting.py` 35 of 69 commits fix-like).
4. **The workbook path**: 13 files, about 11,100 lines, matched to the Copilot files rule by
   rule; its reader and formulas may become the builder's back end (02).
5. **Workflows and Decisions**: `workflows.py` 2,647 lines, `decisions.py` 2,162, about 3,500
   of `project.py`, seven notebooks.
6. **Upgrades**: about 2,500 of `upgrades.py`'s 3,079 lines are the steps up to 8.10, with 12
   frozen versions in `tests/upgrade_from/`; Q5 removes them.
7. **Lineage state and difference** (8.8): 1,758 lines and a hook in every Project action;
   the user asked for it, and neither the builder nor the loop changes that.

Not needed if the builder writes the logic and a Scheduled run loops: `run_values.json`,
`START_FROM` and `leave_out` (a failed day skipped). Smaller: the Seed (the loop from an
early day), Run values, `new_run_value`, Guards, Hivevars, Convertible Hive (a fallback).
Needed only while convert stays: Script tags, compare, OVERWRITE.
