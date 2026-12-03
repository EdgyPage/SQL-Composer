# Nothing left behind

Type: task
Status: open
Blocked by: -
Size: M

## Question

Partial starts left stray files the user deleted by hand. Three Project actions write before
a later refusal, and `project.check()` can't see some of what is left.

## Settled

The map's Q6: a Project action that refuses writes nothing; and `check()` names each stray
file it can't see today, with the call that removes it.

- convert: a table that reads itself gets its Table reference written early
  (`_write_first_reference`, `project.py:4982`), never registered when the table then fails
  (`:4298-4305`): registered with it, or taken back.
- `new_table(queries=...)`: references registered before a later refusal (`:795-806`).
- `write_decisions` with `"keep": False`: files moved before the sources step that can refuse
  (`:6460-6461`).
- `add_references` keeps what it could and raises `SkippedTables`, by design: unchanged.
- `check()`: a Conversion folder no registry row names, a `fresh/` copy, a Table reference no
  row names, each named with its remove call.

## Done when

- **Tests**: each of the three refused partway writes nothing (the Project's files as before,
  byte for byte); `check()` naming each kind of stray, and naming none in the Example projects.
