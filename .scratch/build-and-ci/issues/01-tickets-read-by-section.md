# Tickets read by section

Type: task
Status: resolved
Blocked by: -
Size: S

## Question

A phase builder reads only the sections of a ticket it needs (map Q7). Today a ticket has
Question, Settled, Done when and Answer, no list of the files it may edit, and no place for
one phase to leave a note for the next.

## Settled

Map Q7. Every ticket from this effort on has, after Done when:

- `## Files`: each file the ticket may edit, one per line, with what changes in it. A builder
  edits nothing else but the routine outside edits `builder.md` lists, each noted in one line
  under Comments; anything else is left undone and reported in `outsideFiles`.
- `## Comments`: notes a phase leaves for a later one, or for a later ticket, appended.

Each map has a "Who owns which file" table; tickets that run side by side share no file.

## Done when

- `docs/agents/issue-tracker.md` describes the two sections and the map's table, and says a
  builder reads a ticket by section.
- `.claude/agents/builder.md` exists, `model` unset so the script picks: this repo's builder.
  It holds EDA_Helper's narrow-reading rules (see the map's Notes), fitted here:
  `.venv/Scripts/python` only; a worktree's own `.venv`, never a link (memory
  `worktree-own-venv`); test output to a file and only the failures read; only the tests
  touched, by node id; no push, merge or branch switch; the hooks obeyed, never bypassed. Its
  routine outside edits: the snapshots (`tests/snapshot/known*.txt`, rewritten only by
  whole-suite runs with `SNAPSHOT_WRITE=1`), `docs/main/*.html` written again by their tools,
  `copilot/` written again from `tools/copilot_sources/`, and `CHANGES.md`'s line.
- This effort's tickets, and `.scratch/toolbox-8-12/`'s, have both sections.

## Files

- `docs/agents/issue-tracker.md`: the two sections and the table.
- `.claude/agents/builder.md`: new.

## Comments

- Code review (Sonnet, both axes): no hard violation, no missing requirement. Answered:
  - builder.md has no `model:` line, unlike the other agents: deliberate, as Done when says
    ("`model` unset so the script picks"); ticket 02's script names the model for each phase.
  - `.claude/workflows/phased-build.js` doesn't exist yet: a forward reference to ticket 02,
    which is blocked by this one.
  - "Never commit unless the prompt says this phase commits", "never touch another worktree",
    and a missing `.venv` being a block: kept from EDA_Helper's builder (the map's Notes),
    since only the finish phase commits and each ticket has its own worktree.
  - The order of sections, Answer last, is the order every ticket already has.
  - The Files rule is said in both files: issue-tracker.md points at builder.md for the list
    of routine edits rather than repeating it.

## Answer

`docs/agents/issue-tracker.md` gains "A ticket's sections": Question, Settled, Done when,
Files, Comments, then Answer; that a builder reads a ticket by section; and each map's "Who
owns which file" table. `.claude/agents/builder.md` is this repo's builder, its `model` unset
for ticket 02's script to pick: EDA_Helper's narrow reading, fitted here (`.venv/Scripts/python`
only, the worktree's own `.venv` never a link, tests by node id with output to a file, the
hooks obeyed, no push, merge or branch switch), with this repo's four routine outside edits.
Both efforts' tickets already had `## Files` and `## Comments`.
