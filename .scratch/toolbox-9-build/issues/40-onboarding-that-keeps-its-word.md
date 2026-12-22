# Onboarding that keeps its word, and a table created

Type: task
Status: open
Blocked by: 35
Size: L
User-facing: yes

## Question

Refusals that lose nothing, a write that never sends an unanswered tag, and the first CREATE as a Project action.

## Settled

The findings ONB-1 to ONB-5, ONB-8, ONB-9, H8 of the [review](../reports/review-of-waves-7-to-14.md): read each one's
Evidence and Verifier before writing its test. Each fix has a test that fails without it, made
the way the reviewers reproduced it. B1 to B14 hold.

## Done when

- A table with a Script tag still unanswered is refused by `create`, `write()` and a Scheduled run, naming its line; `hive()`, `preview()` and `export()` still show it (ONB-1).
- A refused `add_table`, `convert`, `convert_workbook` or `compare` puts back only the files it wrote. `admin/log.csv` keeps each line of what was sent and gains one saying the action failed; nothing in `scheduled_runs/` is touched (ONB-2).
- `check()` names a workbook Decision whose value isn't what was converted, with the call that converts it again (ONB-3).
- Names are read without case, as Hive reads them: `OPS.Job_Events` and `ops.job_events` are one file (ONB-4).
- Converting again archives the old `.compare.md` and `.hivevars` with the rest, from one list of a table's files that `remove()` shares (ONB-5). `convert` writes the `.hivevars` that `export()` would (ONB-8). A file with a byte-order mark converts through `files=` (ONB-9).
- `SavedTable.create(execute)` sends the table's own `create()`: refused when it isn't external or isn't a Dev or Prod table, logged as a send and an action, the Lineage state recorded (B14). The workbench shows it; the onboarding notebook says when to use it and stays free of warehouse writes (H8).

## Files

- `onboarding/`
- `tables_9.py`, `project_9.py` (`check`), `project.py` (`scripts_given`), `project_files.py`
- `project_templates.py`
- their tests

## Comments
