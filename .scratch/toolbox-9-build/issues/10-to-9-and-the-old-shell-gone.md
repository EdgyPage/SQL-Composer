# to_9, and the old shell deleted

Type: task
Status: open
Blocked by: 05, 06, 07, 08, 09
Size: L

## Question

P7 (planning 08 Q3, Q4): the Upgrade, the Example projects remade, the old shell deleted.

## Settled

The spec, `.scratch/toolbox-9-build/spec.md`, and the planning map's ticket it names.

## Done when

- `upgrades.to_9` after the steps to 8.13, as the spec's Implementation Decisions say; nothing in `scheduled_runs/<name>/` moved, renamed or taken out; the steps before 8.10 deleted.
- The Example projects remade on 9's layout; those of 8.13 frozen in `tests/upgrade_from/8.13/`; Upgrades from 8.10 and 8.13 pass.
- The old shell deleted: `project.py`, `workflows.py`, `decisions.py` and what only they used.
- The raise to 9 asked of the user before `version.txt` changes.

## Files

- `sqlglot_composer/upgrades.py`, `version.txt`, `tests/upgrade_from/8.13/`, `example_projects/`, the old shell's files.

## Comments
