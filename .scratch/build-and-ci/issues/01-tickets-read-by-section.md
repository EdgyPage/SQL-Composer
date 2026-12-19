# Tickets read by section

Type: task
Status: open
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
