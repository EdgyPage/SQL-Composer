# AGENTS.md

This file is for any coding agent working in this repo, whichever model runs it. The repo was
built with Claude Code, so its rules live in `CLAUDE.md` and its tooling in `.claude/`. Neither
is Claude-only: read them as written. This file adds two things: how to do by hand what Claude
Code did automatically, and where the work in progress stands.

## 1. Read these first

1. `CLAUDE.md`: every rule of the repo. Branches, checks, records kept local, no local paths in
   git, drift, offline, the definition of done, the maintainer agents. All of it applies to
   you. Where it names a Claude model (`sonnet`, `opus`), use the model you have.
2. `docs/agents/standards.md`: the coding standard no test can hold. The reviewer reads it.
3. `CONTEXT.md`: the glossary. Use its words in code, docstrings and refusals.
4. `docs/agents/issue-tracker.md` and `docs/agents/triage-labels.md`: how tickets are kept
   (local Markdown under `.scratch/<effort>/`, a `Status:` line in each).
5. The map of the effort you're working on. Read its Notes before working a ticket.

## 2. What Claude Code enforced that you must now do yourself

Claude Code ran four hooks before each tool call (`.claude/settings.json`). Your agent won't
run them, so do each check by hand at the moment named.

| Hook | What it refused | Do this instead |
|---|---|---|
| `.claude/hooks/protect_main.py` | Any commit or file edit while `main` is checked out | Never check out, commit to, move or push `main`. Only `tools/export_clean.py` writes it, and pushing `main` is the user's step. |
| `.claude/hooks/offline_hook.py` | An edit that adds network code, dynamic imports, `exec`, and the like | After any edit, run `.venv/Scripts/python -m pytest tests/repo/test_offline_policy.py tests/repo/test_code_audit.py`. A new `ALLOWED` entry in `tools/offline_policy.py`, or a new `AUDITED` entry in `tools/code_audit.py`, needs the user's OK first. |
| `.claude/hooks/local_paths_hook.py` | A commit holding an absolute user path, the user's folder name, a Temp or AppData path, or an email | Before each commit, run `.venv/Scripts/python -m pytest tests/repo/test_local_paths.py`. Write paths relative to the repo, or as `<user folder>` and `<scratchpad>`. |
| `.claude/hooks/drift_gate.py` | Pushing `dev` or `toolbox-9` while a commit has no drift review line, an item in `.scratch/drift.md` is open, or the newest nightly failed | Push only when the user says so. Before pushing, run the drift review yourself (below) and check `.scratch/drift.md` has no open `- [ ]` item. |

You can run a hook against a pretend call to see what it would say: pipe it JSON shaped like
`{"tool_name": "Bash", "tool_input": {"command": "<the command>"}, "cwd": "."}`. It prints a
`deny` decision when it would refuse, and nothing when it would allow.

**The drift review.** Run a fresh agent with `.claude/hooks/drift-reviewer.md` as its
instructions, over every commit the push sends. `.claude/hooks/drift_list.py` (its
`new_commits`) is the code that lists them. The reviewer adds one open item per finding to
`.scratch/drift.md`, and one line per reviewed commit under "Reviewed commits". Fix the open
items as your next commits.

## 3. The maintainer agents, without Claude Code

Each file in `.claude/agents/` is a role prompt: its YAML header (name, tools, model) and its
body are the instructions. To "spawn" one, start a fresh agent or session with that file's body
as its brief and the task the doc names. Keep each fresh: the separation is the point.

- **Builder** (`.claude/agents/builder.md`): builds one phase of one ticket in its own
  worktree. The phases, in order: failing tests; the implementation; the tests near the change
  (a fresh fixer each round); the code review and a fixer; the beginner reader and a wording
  fixer (user-facing tickets only); the whole suite at both sqlglots; the finish (the ticket's
  Answer and one commit). In Claude Code, `.claude/workflows/phased-build.js` drove these.
  Without it, run the phases one after another yourself, each fresh, handing off through the
  worktree's diff and the ticket's `## Comments`.
- **Code review**: two independent reviewers over the ticket's diff, never one, and never
  merged into one report. The Standards axis (`.claude/agents/review-standards.md`) checks
  against `docs/agents/standards.md`. The Spec axis (`.claude/agents/review-spec.md`) checks
  against the ticket's "Done when". Fix the findings, or answer each in the ticket.
- **Beginner reader** (`.claude/agents/beginner-reader.md`): reads what a beginner sees and
  reports each place it had to stop. It only advises; its report goes in
  `.scratch/<effort>/reports/`, and the user decides what changes.
- **Drift reviewer**: as in section 2.

`CLAUDE.md` asks that each run be recorded in the local ledger with `tools/eval_runs.py
record`. Pass `--model` your model's name.

Each worktree gets its own `.venv` (`py -3.13 -m venv .venv`, then `.venv/Scripts/python -m
pip install -r requirements-dev.txt`). Never link one, and never use a bare `git stash`.

## 4. Where the work stands (2026-12-20)

**Toolbox 8.13** is built and on `dev`. It will never be exported: `main` goes from 8.10
straight to 9.

**Toolbox 9** is built on the branch `toolbox-9`, never on `dev` until its last ticket, 33. Its
spec, map and tickets are on that branch only, at .scratch/toolbox-9-build/ (spec.md, map.md,
issues/, reports/). Check out `toolbox-9`, or its worktree `.claude/worktrees/toolbox-9`, to
read them. The map's "Decisions so far" says what each merged ticket did, and its Notes and
"Settled" lines (B1 to B14) are the user's design answers.

- Merged into `toolbox-9`: tickets 01 to 07, 11, 18 and 20.
- Wave 6 (08, 12 and 19) was building when this was written. If its worktrees
  (`.claude/worktrees/t9-08-admin`, `t9-12-change`, `t9-19-drawn`) still hold uncommitted
  work, the map's Decisions or the tickets' Comments say how far each got.
- Next, in waves: 09 and 10; 13, 21 and 22; 14, 15 and 34; 16; 17; 23; 24; 25; 26; 27; 28; 29,
  30 and 31; 32; 33. Each ticket's "Blocked by" line is the order.

**How a wave was run (the coordinator's steps):**

1. From the tip of `toolbox-9`, make one worktree per ticket, on branch `claude/t9-<n>-<word>`,
   each with its own `.venv`.
2. Build each ticket through the builder's phases (section 3).
3. When a ticket stops on a file outside its "Files" list, add a "Coordinator" comment to the
   ticket that widens the list, then go on. A builder's routine edits are listed in
   `.claude/agents/builder.md`.
4. Squash each ticket to one commit: `feat(9): <n> <title> (toolbox-9-build ticket <n>)`,
   carrying the ticket's Answer, with its `Status:` set to resolved.
5. Merge the tickets into `toolbox-9` one by one, resolving conflicts by hand.
   `tools/toolbox_registry.py` conflicts in most waves: keep every side's lines.
6. Run the whole suite on the merge, at both sqlglots, writing the snapshots:
   - Delete `.pytest_cache/memo` and every `__pycache__` folder under `sqlglot_composer/`,
     `tools/` and `tests/`. The code audit reads stray `.pyc` files as findings.
   - Run `SNAPSHOT_WRITE=1 .venv/Scripts/python -m pytest -q -rfE` at the pin.
   - Delete the memo again, then run the same with sqlglot 30.34.0 first on `PYTHONPATH`. That
     sqlglot is the one the engine module's `_NEWEST_TESTED` names (in the core folder on
     toolbox-9). Install it into a folder of its own with `pip install --target`.
   - Check each run's real exit code, then commit the snapshots.
7. Add one line per ticket to the map's "Decisions so far".

**What the merges taught:**

- project_9.py, tables_9.py and the modules in the `lineage` folder import one
  another, so they import each other as whole modules (`from . import project_9`, then
  `project_9.Project`), never a name from one at the top. Doing otherwise makes an import loop
  that only shows when tickets are merged. Check each new merge with
  `.venv/Scripts/python -c "import sqlglot_composer.tables_9"`, and the same for `project_9`
  and `lineage`.
- `docs/agents/standards.md`'s tree rules (`tests/repo/test_standard.py`) refuse a private name
  defined in two modules, a dense comprehension and `next()` with a default. Share one public
  helper rather than copying one.
- `docs/main/examples.html` must be regenerated (`tools/example_gallery.py`) when a public
  docstring's example changes.
- The usability loop's lock test sometimes fails on Windows with a PermissionError on its own
  temp folder. It touches no Toolbox code; run it again.

**Waiting on the user** (don't decide these yourself):

- **The raise to 9, at ticket 28.** Never raise the version without the user's OK.
- **The beginner readers' open stops.** Each is in a report in the reports folder named above,
  and in the ticket's Comments. Notable ones:
  - 05's: a column named `logic`.
  - 06's: which UPPER_CASE names count as Decision lines; friendlier refusals.
  - 11's: a glossary entry for Promotion; `promote` as a public name.
  - 18's: 8.x wording that the 9 calls still reach.
  - 20's: the word "builder".
- **Pushes.** Push `dev` or `toolbox-9` only when the user says so, after the drift review.
  Never push `main`.

The user's standing rules, from the work so far:

- Every table is external, and a drop purges its data and its metadata.
- No Project action drops a table or a Partition to change its columns.
- Every change to a Saved table goes through a Project action that logs itself in
  `admin/log.csv` and the Lineage state (B14).
- An Upgrade never moves, renames or removes a file in a Project's `scheduled_runs/<name>/`.
