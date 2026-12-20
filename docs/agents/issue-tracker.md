# Issue tracker: Local Markdown

Issues and specs for this repo live as markdown files in `.scratch/`, on the `dev` branch only.

This repo has a GitHub remote (`EdgyPage/SQL-Composer`) but does **not** use GitHub Issues.
Create and read files under `.scratch/` instead.

## Conventions

- One effort per directory: `.scratch/<effort-slug>/`
- Tickets are one file each at `.scratch/<effort-slug>/issues/<NN>-<slug>.md`, numbered from `01`
- Triage state is a `Status:` line near the top of each issue file (see `triage-labels.md`)
- Comments append to the bottom of the file under a `## Comments` heading

## A long-running branch: toolbox-9

Toolbox 9 is built on `toolbox-9`, cut from dev once 8.13 merged (`.scratch/toolbox-9-build/`,
ticket 01), so dev can still ship 8.x; it merges into dev only at that map's last ticket. CI
runs on its pushes as on dev's, and the drift gate reviews them as dev's. The export refuses
from it, as from any branch but dev. Its map and tickets move with the code, on `toolbox-9`.

An 8.x fix made on dev is merged forward: on `toolbox-9`, `git merge dev`, resolving any
conflict toward 9's layout, then the whole suite. Never merge `toolbox-9` into dev before its
last ticket.

## A ticket's sections

From Build and CI on (`.scratch/build-and-ci/map.md`, Q7), a ticket's sections come in this
order, each a `## ` heading:

1. **Question**: what the ticket is for.
2. **Settled**: what the user settled, often pointing at the map's Qs.
3. **Done when**: what must hold for it to resolve.
4. **Files**: each file the ticket may edit, one per line, with what changes in it, as
   `` - `path`: what changes ``. A builder edits nothing else but the routine outside edits
   `.claude/agents/builder.md` lists, each noted in one line under Comments; anything else it
   leaves undone and reports in its `outsideFiles`.
5. **Comments**: notes a phase leaves for a later phase, or for a later ticket, appended at
   the bottom, never rewritten.
6. **Answer**: added when the ticket resolves.

A builder reads a ticket by section, not whole: it finds the headings with `grep -n "^## "`
and reads only the sections its phase needs, so the phased build
(`.claude/workflows/phased-build.js`) keeps each phase's context small.

Each map has a **Who owns which file** table: each file its tickets edit, and the one ticket
that owns it. Tickets that run side by side share no file; a file two tickets need goes to
one of them, or the second waits on the first with `Blocked by:`.

## When a skill says "publish to the issue tracker"

Create a new file under `.scratch/<effort-slug>/` (creating the directory if needed).

## When a skill says "fetch the relevant ticket"

Read the file at the referenced path. The user will normally pass the path or the number.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a file with one **child** file per ticket.

- **Map**: `.scratch/<effort>/map.md`, carrying a `Label: wayfinder:map` line.
- **Child ticket**: `.scratch/<effort>/issues/NN-<slug>.md`, with the question in the body. A
  `Type:` line records the ticket type (`research`/`prototype`/`grilling`/`task`); a `Status:`
  line records `open`/`claimed`/`resolved`.
- **Blocking**: a `Blocked by: NN, NN` line near the top (`Blocked by: -` when none). A ticket is
  unblocked when every file it lists is `resolved`.
- **Frontier**: scan `.scratch/<effort>/issues/` for files that are open, unblocked and
  unclaimed; the lowest number wins.
- **Claim**: set `Status: claimed` and save before any work.
- **Resolve**: append the answer under an `## Answer` heading, set `Status: resolved`, then append
  a context pointer (the ticket's name as a link, plus a one-line gist) to the map's
  Decisions-so-far.
- **Research findings** live on a throwaway `research/<name>` branch; the ticket carries a
  `Findings:` line naming the branch and file.
