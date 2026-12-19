# Convert stops before it overwrites

Type: task
Status: open
Blocked by: -
Size: L
User-facing: yes

## Question

The user wants to redo a conversion in the same Project with slightly different SQL, over the
same reference tables, and be asked file by file before anything is overwritten (map Q11, Q12,
Q22, Q23, Q27). Today convert keeps a changed file and writes the new one in `fresh/`, or with
`overwrite=True` writes over everything without a list.

## Settled

- **The stop.** Before it writes anything, `project.convert` works out every file it would
  write. A conflict is one that exists with other contents, whoever wrote it (this batch's
  last run, another batch, a finished batch, the user). On any conflict the batch not answered
  in `overwrite`, convert writes nothing, nothing at all, and refuses with every conflict
  across the batch's scripts at once, ending in a ready-to-paste block:

      OVERWRITE = {
          "tables/daily_fails_mart/daily_fails_mart.ipynb": "overwrite",  # replaces yours; the old one goes to admin/removed/
          ...
      }

- **The answers.** `project.convert(..., overwrite=OVERWRITE)`: a dict of each file, relative
  to the Project, to `"overwrite"` or `"keep"`, or `{"all_files": "overwrite"}` (or `"keep"`).
  Run again, it archives each overwritten file to `admin/removed/` first, then writes;
  `"keep"` leaves the file and writes nothing in its place. It stops again only on a conflict
  the answers don't name. An answer naming a file with no conflict is refused, naming it.
- **A finished name.** Converting under a finished batch's name is a conflict on the finished
  folder like any other; overwriting archives that folder.
- **Source tables' Table references** are never a conflict: convert keeps them as they are,
  as today.
- **`fresh/` goes**; `check()` stops naming fresh copies and names a batch whose last run
  stopped on conflicts, with the line to answer them.
- **`overwrite=True`**, for 8.12 only, means `{"all_files": "overwrite"}`, with a warning
  naming the new way.
- **The notebook.** The convert Workflow's names cell gains `OVERWRITE = {}` with a comment
  saying when to fill it; step 1 passes it. Each warning is explicit: the file, that it will
  be replaced, where the old one goes.
- Nothing refused leaves anything behind (8.11's `put_back_if_refused`).

## Done when

- A Project test converts a batch, changes one file and its SQL, converts again: nothing is
  written, every conflict is listed with the `OVERWRITE` block; answered, the overwritten
  files are in `admin/removed/`, the kept ones untouched, a source reference untouched.
- The same under a finished batch's name.
- `check()` names a batch stopped on conflicts; no test or doc names `fresh/` but the Upgrade
  (ticket 07).
- `overwrite=True` warns and overwrites all.

## Files

- `sqlglot_composer/project.py`: `convert`, `_convert_batch`, `_BatchFiles`, `FRESH` and its
  users, `_refuse_a_finished_name`, `check()`'s fresh copies.
- `sqlglot_composer/refusals.py`: the stop's refusal.
- `sqlglot_composer/workflows.py`: the convert notebook's names cell and step 1.
- `tests/`: the convert tests that read `fresh/`, and new ones.

## Comments
