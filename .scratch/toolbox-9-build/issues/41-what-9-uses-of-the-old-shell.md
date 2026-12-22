# What 9 uses of the old shell, moved out of it

Type: task
Status: open
Blocked by: 36, 38, 39, 40
Size: L
User-facing: no

## Question

Ticket 28 is a deletion only once nothing 9 keeps imports `project.py`, `workflows.py` or `decisions.py`. This ticket moves and changes no behaviour.

## Settled

The findings O4, F10, H3, ONB-6, U11 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- No module 9 keeps imports `project`, `workflows` or `decisions`, at its top or inside a function: a test lists the modules 28 deletes and holds it. O4's evidence is the list to work from.
- Each thing moved has one home, which the old shell imports back until 28: conversion and comparison helpers in `onboarding/` (or, where the registry's one-way boundary stops the old shell reading them, a neutral module 28 folds in); `writes_of`, `one_line_message`, `ProjectReport` and the like in a small shared module; the Decision types and texts in one small module, those the engine uses in `core/`; the Database settings' reader beside the Project.
- What the Upgrade needs of 8.x, its driver, its steps to 8.11 to 8.13 and the notebook writers they call, in the upgrade modules alone: an 8.10 Project still upgrades to 9 with the three files made unimportable (tested).
- Public builders in `admin.py` for ADD COLUMNS, CHANGE COLUMN and the purging DROP TABLE, so `tables_9` uses no private name of `admin`.
- No test of behaviour changes; every generated output keeps its bytes.

## Files

- the modules O4 names
- `tools/toolbox_registry.py`
- `tests/repo/`

## Comments
