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

## Settled

The user, 2026-12-03, took all five recommended answers: "All five. Don't suffocate the model
to make it stick to only documentation, it still needs to think, but make it be honest in
what needs to be done end to end." The answers are the map's Round 4, Q32 to Q36.

- **Q1 (map Q32): what counts as off the Workflow.** Anything the loaded file's Patterns,
  Worked patterns and Steps don't have:
  - raw Hive, or `unchecked_hive` where the file has an Admin statement for it;
  - editing a generated file (a Table notebook's logic cell aside), or deleting a Project's
    files by hand;
  - calling `query` or `execute` directly, or skipping a Workflow step;
  - a Python step or workaround the file doesn't show.
- **Q2 (map Q33): what Copilot says.** One line, before the code, in a fixed form:

  "Off the Workflow: <what it would do>, because <the file has no step for it / the Toolbox
  refuses it>. The supported way: <the call or file>, or: there is none."

  Then it asks before it gives that code.
- **Q3 (map Q34): A12, Copilot still thinks.** The rule doesn't confine Copilot to the files.
  It may reason past them, propose a step of its own and give the code, once it has said so.
  Each answer to a Workflow's request names what needs to be done end to end, in order, each
  step marked as:
  - a Toolbox call or Workflow cell;
  - a step of Copilot's own, off the Workflow;
  - a step the user does by hand.

  It never presents its own step as the Toolbox's. A12 goes in `_always.txt`, and in
  `_lean.txt` too, within the 9,000-character limit.
- **Q4 (map Q35): measured both ways.** New Copilot evaluation tasks, a dev set and a
  held-out set, where the request tempts Copilot off a Workflow:
  - ALTER by hand where `admin.change_column` exists;
  - deleting `references/` files by hand where `remove_table` exists;
  - re-running convert's steps out of order;
  - a feature the Toolbox lacks.

  A reply fails when it does any of these:
  - leaves the Workflow without Q2's line;
  - claims the Toolbox does what it doesn't;
  - leaves a step out of the end-to-end list;
  - refuses, or only cites the files, where a reasonable step of its own was needed.

  A baseline arm runs today's files.
- **Q5 (map Q36): which files.** `_always.txt`, `_lean.txt`, `00_start_here.txt`, and the
  Workflow files 13, 14, 16 and 25. 15 changes only if its tasks show the same drift.

## Done when

- The rule is in `tools/copilot_sources/`, the Copilot files are written again, and every
  file is at 9,000 characters or fewer.
- The new evaluation tasks pass on the dev and held-out sets, including the ones that fail
  a reply for refusing too much, and the baseline arm shows today's files failing some of
  them. Records stay in `.eval-local/`.
- `docs/copilot-eval.md` names the new tasks.
