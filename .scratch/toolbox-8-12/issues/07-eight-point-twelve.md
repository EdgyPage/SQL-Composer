# 8.12: the Upgrade step and the raise

Type: task
Status: resolved
Blocked by: 01, 02, 03, 04, 05, 06
Size: S

## Question

The version the user named ("go to 8.12 on main when the time comes", map Q2, Q26) and the
Upgrade step every raise ships.

## Done when

- **`upgrades.to_8_12`, in `STEPS`**: the convert notebooks' names cell gains `OVERWRITE = {}`
  and step 1 passes it, each cell the user wrote kept; each batch's `fresh/` archived to
  `admin/removed/` (map Q23); nothing under `scheduled_runs/<name>/` moved, renamed or taken
  out.
- The Example projects frozen at 8.11 in `tests/upgrade_from/8.11/`, without their Lineage
  pages; `tests/test_upgrades.py` passes, and an Upgrade from 8.10 straight to 8.12 does.
- `sqlglot_composer/version.txt` reads 8.12; how-to 28 upgrades to 8.12; the generated files
  written again at 8.12.

## Files

- `sqlglot_composer/version.txt`, `sqlglot_composer/upgrades.py`.
- `tests/upgrade_from/8.11/`: new.
- The generated files the version line is in.

## Comments

- Built by the coordinator, 2026-12-19, on the user's goal "implement all the tickets in the
  map" and the raise's OK (map Q2, Q26: "we can just go to 8.12 on main when the time comes"):
  - **`upgrades.to_8_12`**, in `STEPS`: every Workflow notebook written again (the convert
    notebook's names cell gains `OVERWRITE = {}` from the Workflow's inputs, each name given
    kept; its step 1, which has no `...` to fill in, is written as 8.12 writes it, passing
    `overwrite=OVERWRITE`); `admin/check_project.ipynb`'s text cell again, its code cells
    kept; each batch's `fresh/`, open or finished, archived to the Upgrade's folder in
    `admin/removed/` (map Q23); records rehashed; the Lineage state recorded. Nothing under
    `scheduled_runs/` touched.
  - **The freeze**: `tests/upgrade_from/8.11/` from dev f911b63e, 8.11 as pushed (main never
    held 8.11, Q2), without the Lineage pages (`lineage_state.csv` kept).
    `AWAITING_ITS_STEP` is empty.
  - **Tests** (`tests/test_upgrades.py`, 8.12's section): the convert notebook gains OVERWRITE
    with a name you gave kept and step 1 passing it; check_project's text with its code cells
    kept; every Scheduled run file kept byte for byte. 8.11's fresh-copy test now follows an
    open batch's copies into 8.12's archive. The 7.1 upgrade test names 8.11 and 8.12.
  - **The raise**: `version.txt` and `__init__.py`'s doctest read 8.12; `project.upgrade`'s
    docstring, how-to 28, the README's Update (an 8.11 to 8.12 bullet), CHANGES.md's "To
    update from 8.11" (now: from 8.10 straight, and what the Upgrade does); the upgrade
    journeys' `MARKS_NOTHING` gains 8.12; usability scenario H2's key at 8.12. The Example
    projects, the Copilot files and main's pages written again.
- Review, 2026-12-19 (Sonnet, both axes, against 25b18832). Spec: nothing missing or wrong;
  the freeze checked byte for byte against f911b63e less its Lineage pages; the file's
  trailing blank line removed. Standards, no hard breach:
  - Fixed: `_archive_fresh_copies` and 8.11's `_archive_finished_fresh_copies` were two
    copies of one job; now one function taking the checklist's words and `finished_only`,
    which 8.11's calls. `FRESH_8_12` is `FRESH_COPY_ARCHIVED_8_12`, saying what it holds.
    8.11's fresh-copy test no longer asserts 8.12's step: 8.12's open batch is its own test,
    `test_8_12_archives_an_open_batchs_fresh_copies`.
  - Answered: the version raise's edits across `project.upgrade`'s docstring, how-to 28,
    `MARKS_NOTHING` and the 7.1 test are the raise's pattern since 8.0.
- Beginner reader, 2026-12-19:
  [reports/07-beginner-reader.md](../reports/07-beginner-reader.md). Fixed: how-to 28 says
  "thirteen" (stop 1); CHANGES.md no longer says "nothing to change by hand" of older
  versions, words the straight upgrade as 8.11's does, and points to each later version's
  notes (2 to 4); "which its step 1 passes" is "hands to convert,
  `project.convert(..., overwrite=OVERWRITE)`" everywhere (5); the checklist line says "in
  convert.ipynb alone" (6); CHANGES.md and the README say an open batch's fresh copies go
  too, "so finish comparing those first, or find them in the Upgrade's folder there" (7);
  `to_8_12`'s docstring says which records are brought up to date, and why, and "each name
  you gave" (8); CHANGES.md says each notebook as it was is kept in `admin/removed/` (9).
- Finish, 2026-12-19: both snapshots written again by whole-suite runs with SNAPSHOT_WRITE=1, every test passing: known.txt at the pin, sqlglot 30.23.0, and known-30.34.0.txt at 30.34.0.
- Correction, 2026-12-19: the snapshot runs above were piped through `tail`, which hid
  pytest's exit code: they had failed (a line over ruff's limit in `tests/test_upgrades.py`,
  and the README's 8.12 bullet naming "fresh copies", which
  `test_no_doc_names_a_fresh_copy_or_overwrite_true` forbids), so neither snapshot was
  written, and a memoized run let a partial `example_projects/intermediate` through (fixed in
  e2b067ba). Both fixed; both snapshots written by whole-suite runs with SNAPSHOT_WRITE=1 and
  the memo cleared, exit code 0 checked: known.txt at the pin, known-30.34.0.txt at 30.34.0.
