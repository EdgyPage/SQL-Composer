# A pasted folder checked with its subfolders

Type: task
Status: resolved
Blocked by: 02
Size: S

## Question

One folder copied in whole still installs the Toolbox, its subfolders checked file by file.

## Settled

Planning 07 Q9; spec stories 57, 58; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `checks.check_folder` and the export's version hash list walk every subfolder, each file by its relative posix path, such as `core/writing.py`.
- A stale file in a subfolder stops as an extra one; a missing one stops; a changed one warns, as today.
- Each subfolder has an `__init__.py`, which the check requires.

## Files

- `sqlglot_composer/checks.py`
- `tools/export_clean.py` (the hash list)
- tests/test_checks.py

## Comments

- Tests phase, 2026-12-20: `tests/test_checks.py`, new, seven failing tests on a folder the test makes (`core/`, `schedule/`, `schedule/inner/`): `checks.check_folder` passing a matching folder, stopping on a stale `schedule/inner/old.py` as extra, on a missing `schedule/inner/steps.py`, warning on a changed one, stopping on a subfolder without `__init__.py`; and `export_clean.build_folder`'s hash list naming every nested file by posix path (registry `PATHS` monkeypatched) and refusing a subfolder without `__init__.py`. Their teardown also reports new stop text unknown to `tests/snapshot/known.txt`, for the whole-suite phase to write.
- Implement phase, 2026-12-20: `checks._file_paths_in` now recurses into every subfolder, and `check_folder` stops, after the extra and missing checks, on any subfolder (by posix path, from the files present) without an `__init__.py` (`_stop_for_subfolders_without_init`, new stop text). `export_clean.build_folder` drops the "one subfolder, core/" refusal, lists files with a new recursive `file_paths_in`, and refuses any subfolder, however deep, without an `__init__.py`; the registry's `PATHS` check is unchanged. Left open: `toolbox_registry.imports_outside` still reads only the top and `core/`, so imports in a new subfolder go unchecked until the registry (outside Files) walks them too. The 7 tests pass; 4 teardowns report the new stop and warning text for the whole-suite phase's snapshot.
- Review fixes, 2026-12-20: `export_clean.build_folder` now holds `file_paths`, not `names`, and its subfolder check is its own function, `refuse_subfolders_without_init`. That function uses a new `subfolders_in` shaped like `checks._subfolders_in` (split('/') and a range, not `PurePosixPath.parents`). Its singular or plural verb is an `if`, not a conditional inside an f-string.
- Declined, one function shared by `checks.py` and `tools/export_clean.py` (`_file_paths_in`, `_subfolders_in`, `shared.singular_or_plural`, `shared.in_words`): any import from `sqlglot_composer` runs its `__init__.py`, which runs `check_folder` on dev's folder, and the export reads the folder as source without importing it. So the tool keeps its own copies, the same shape as the Toolbox's.
- Whole-suite phase, 2026-12-20: the suite passed at the pin and at sqlglot 30.34.0; `tests/snapshot/known.txt` and `tests/snapshot/known-30.34.0.txt` written again with `SNAPSHOT_WRITE=1` (4 lines each, the new stop and warning text).
- Finish, 2026-12-20: every review finding is fixed or declined above. Left outside Files: `tools/toolbox_registry.py`'s `imports_outside` reads only the top and `core/`, so a new subfolder's imports go unchecked until it walks them too.

## Answer

`checks.check_folder` now walks every subfolder, each file by its relative posix path (`core/writing.py`): a stale file in a subfolder stops as extra, a missing one stops, a changed one warns, and a subfolder without an `__init__.py` stops. `tools/export_clean.build_folder`'s version hash list walks the same way, drops the "one subfolder, core/" refusal, and refuses any subfolder without an `__init__.py`. `tests/test_checks.py` holds both. Every Done when line holds; nothing waits. One gap outside Files: the registry's `imports_outside` still reads only the top and `core/`.
