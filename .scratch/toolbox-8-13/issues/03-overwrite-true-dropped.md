# overwrite=True dropped

Type: task
Status: open
Blocked by: -
Size: S
User-facing: yes

## Question

8.12 kept `overwrite=True` for one version, meaning `{"all_files": "overwrite"}` with a
warning naming the new way (8.12's map, Q23). 8.13 drops it (map Q7).

## Done when

- `project.convert(..., overwrite=True)` is refused, its fix the `OVERWRITE = {"all_files":
  "overwrite"}` to paste; the 8.12 warning goes.
- No doc, Copilot file or Example project names `overwrite=True`.

## Files

- `sqlglot_composer/project.py` (convert's `overwrite`), `refusals.py`.
- `tests/test_docs_on_converting_again.py`, `tests/test_run_workflow.py`: overwrite=True refused.

## Comments
