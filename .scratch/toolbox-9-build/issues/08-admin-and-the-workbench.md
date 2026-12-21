# admin/, the workbench and the log

Type: task
Status: open
Blocked by: 07
Size: M

## Question

`project.start()` on 9's layout, and what `admin/` keeps.

## Settled

B9, B11; planning 07 Q5; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `project.start()` makes `tables/`, `building_blocks/`, `scheduled_runs/` and `admin/` (`databases.py`, the version file, `removed/`, `lineage/`, `templates/`, `log.csv`, `workbench.ipynb`).
- `admin/workbench.ipynb` as B9; `admin/log.csv` as B11, every action and every Statement sent adding a line.
- The templates a user may edit, in `admin/templates/`, for a Saved table's file and a Scheduled run.

## Files

- `sqlglot_composer/project_templates.py` (9's templates)
- the Project's module (start, the log)
- tests

## Comments
- Coordinator, 2026-12-20: `project_9`, `tables_9` and `sqlglot_composer/lineage/` import
  one another as modules (`from . import project_9`, then `project_9.Project`), never by name,
  as wave 5's merge (97530c8f) left them: a name imported from one of them at the top makes an
  import loop. Keep to it in any import you add.
- Coordinator, 2026-12-20: B14. `admin/log.csv`'s writer is one public function of the
  Project's module, `project_9.log_action(root, action, table, detail)`, which appends one line
  (when, the action, the table, what it did); ticket 12, built beside this one, has its
  change() and remove() call it once both are merged, and the coordinator wires that.
