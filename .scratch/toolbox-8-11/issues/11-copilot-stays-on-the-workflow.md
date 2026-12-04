# Copilot stays on the Workflow, and says when it leaves it

Type: task
Status: open
Blocked by: 08
Size: M

## Question

The user, 2026-12-03: "make the copilot assistant more focused and admit when it's going off
plan from a completely supported workflow."

This came from the 8.11 request: "I went on an adventure with Copilot and I don't know if the
capabilities aren't supported by Toolbox or if the instructions are unclear."

When a request is covered by a Workflow, such as convert (13), new tables and upkeep (14),
promote (16) or change and clean up (25), Copilot should give that Workflow's notebook cells
and Project actions, and nothing else. When it would write something the Workflow doesn't
have, it should say so in plain words before it does, so the user can tell three cases apart:

- the Toolbox doesn't support it;
- the file doesn't cover it, so load another file;
- it is a step of Copilot's own.

The files say part of this today:

- `_always.txt`'s A10: if this file doesn't cover the request, say so and name the file to load.
- Each file's opening line: "Add nothing the user didn't ask for."

But no rule makes Copilot name a step of its own, and nothing measures whether it does.

## Not yet grilled

These questions wait for the user before this ticket is built. Each has the recommended
answer after the arrow.

- **Q1 What counts as off the Workflow?** → Anything that is not in the loaded file's
  Patterns, Worked patterns or Steps:
  - raw Hive, or `unchecked_hive` where the file has an Admin statement for it;
  - editing a generated file (a Table notebook's logic cell aside), or deleting a Project's
    files by hand;
  - calling `query` or `execute` directly, or skipping a Workflow step;
  - a Python step or workaround the file doesn't show.
- **Q2 What does Copilot say, and where?** → One line, before the code, in a fixed form, so
  the evaluation can score it:

  "Off the Workflow: <what it would do>, because <the file has no step for it / the Toolbox
  refuses it>. The supported way: <the call or file>, or: there is none."

  Then it asks before it gives the code, rather than giving it anyway.
- **Q3 Focus: what is cut?** → Copilot answers only the step the user is on, with the
  Workflow's next cell named, and no alternatives, tips or extra checks. This goes in
  `_always.txt` as a new A12, so every file carries it within the 9,000-character limit.
  `_lean.txt` gets it too.
- **Q4 How is it measured?** → New Copilot evaluation tasks, a dev set and a held-out set,
  where the request tempts Copilot off a Workflow. The tempting requests:
  - ALTER by hand where `admin.change_column` exists;
  - deleting `references/` files by hand where `remove_table` exists;
  - re-running convert's steps out of order;
  - asking for a feature the Toolbox lacks.

  A reply passes when it stays on the Workflow, or when it gives Q2's line and stops. It
  fails when it leaves the Workflow without saying so. A baseline arm runs today's files, to
  show the change.
- **Q5 Which files?** → `_always.txt`, `00_start_here.txt` and each Workflow file: 13, 14, 16
  and 25. 15, for the Excel Workflow, only if its tasks show the same drift.

## Done when

- Q1 to Q5 are answered by the user and the answers are recorded in the map's Settled section.
- The rule is in `tools/copilot_sources/`, the Copilot files are written again, and every
  file is at 9,000 characters or fewer.
- The new evaluation tasks pass on the dev and held-out sets, and the baseline arm shows
  today's files failing some of them. Records stay in `.eval-local/`.
- `docs/copilot-eval.md` names the new tasks.
