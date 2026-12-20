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
