# What each part of the Toolbox is for, and what it costs

Type: research
Status: claimed
Blocked by: -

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
