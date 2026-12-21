# The engine into core/

Type: task
Status: resolved
Blocked by: 01
Size: L

## Question

The SQL engine moved into `core/`, unchanged.

## Settled

Planning 08 Q1, 07 Q9; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The engine's modules (the list settled in the first phase from `tools/toolbox_registry.py`: clauses, tables, writing, joins, windows, stacking, lean Hive, calculations and their kin) in `sqlglot_composer/core/` with an `__init__.py`; every public name still imported from `sqlglot_composer`.
- Their tests unchanged but for imports; a test that must change otherwise means the move changed behaviour: stop and ask.
- The whole suite passes at both sqlglots; both snapshots written again.

## Files

- `sqlglot_composer/core/` (the moved modules)
- `sqlglot_composer/__init__.py`
- `tools/toolbox_registry.py`
- the tests' imports, and `tests/` helpers that find a module by name (`toolbox_module`)
- Every repo check and tool that names a moved module's path or the Toolbox's file list:
  `sqlglot_composer/checks.py` (the import self-check, the hash list), `tools/export_clean.py`,
  `tools/offline_policy.py`, `tools/code_audit.py` (their reviewed sites, moved with their file:
  the same site, a new path, needs no new OK), `tests/repo/known_breaks.py`, `tools/` generators
  that read a module's source by path; generated files they write again (`docs/main/`,
  `copilot/`, `example_projects/` if a path appears in them).
- `example_database/`'s imports; `.claude/workflows/phased-build.js` and its test; `CLAUDE.md`
  and `docs/agents/standards.md` where they name a moved file (done by the coordinator).
- `tests/snapshot/known*.txt`, written by the whole suite with SNAPSHOT_WRITE=1.

## Comments

- Coordinator, 2026-12-20: built on `toolbox-9`. A user still pastes one folder: `core/` is a
  subfolder of `sqlglot_composer/`, and the import self-check must still pass on a pasted
  copy (ticket 03 makes it walk subfolders; until then keep it passing, by listing `core/`'s
  files if it must). An `ALLOWED` or `AUDITED` entry moved with its file, unchanged, is not a
  new entry.
- Tests phase, 2026-12-20: the engine settled as `ENGINE` in `tests/repo/test_toolbox_checks.py`
  (the seed's top-level import closure less `decisions`: calculations, clauses, conditions,
  describe, engine, hive_types, joins, keys, kinds, lean_hive, refusals, run_values,
  script_tags, shared, stacking, tables, trees, windows, writing, and `__init__.py`). Six
  failing tests there, on the registry (`CORE`, `CORE_FILES`, `imports_outside` reading
  `core/`), the folder on disk, the public names' `__module__`, and conftest's
  `toolbox_module` finding a file by name in `core/` or at the top.
- Implement phase, 2026-12-20: the 19 modules `git mv`ed into `sqlglot_composer/core/` with a
  docstring-only `core/__init__.py`; every relative import rewritten (`.core.x` from the top,
  `..x` from core/; `from . import` lists split). Registry: `CORE`, `CORE_FILES`,
  `PYTHON_FILES` now the top's files alone, `FILES` the top's entries (core/ among them),
  `PATHS` every file by its path; `imports_outside` reads core/ as "core/<file>". The import
  self-check lists core/'s files as "core/<name>" (one level, ticket 03 walks fully); the
  export copies core/ and hashes it by path; `callers_frame` passes over core/ and the top;
  refusals.py's docstring now prints `sqlglot_composer.core.refusals.GuardRefused`. Tools'
  and tests' imports point at `sqlglot_composer.core` (`engine` and `writing` stay bound on
  the package). Left for the maintainer, outside Files: `example_database/` imports
  `sqlglot_composer.describe` etc. and nothing imports until it points at `.core` (the six
  tests pass with a patched copy); the Worked examples' tracebacks; `phased-build.js`'s
  `sqlglot_composer.engine` line. Left for the next phase: tests that list the folder's top
  (`exported()` in test_import_self_check, test_export_clean's file lists, the `glob("*.py")`
  checks in test_dead_code, test_no_retired_name, test_sqlglot_escaping_toolbox,
  test_misuse_refusals, test_toolbox_checks' `toolbox_files`), and paths like `"refusals.py"`.
- Review fixes, 2026-12-20: checks.py's `_files_in` is now `_file_paths_in`, with one filter,
  `_entries_in`, read at both levels; refusals.py's `core` is `core_folder`; export_clean lists
  each level through one `entries_in`; the registry's comments say `FILES` is one listing of
  the top (the subfolder among it) and `PATHS` every file by its path (kept, not renamed: two
  tests read `FILES`). Tests that listed the folder's top now read core/ too, by path, as the
  self-check and export name them (test_import_self_check's `exported()` and its
  "core/<name>" files, test_export_clean, test_dead_code, test_no_retired_name,
  test_sqlglot_escaping_toolbox, test_misuse_refusals, test_toolbox_checks' `toolbox_files`):
  these and the registry, self-check and export tests pass with example_database's imports
  patched (reverted after). offline_policy.py, code_audit.py and known_breaks.py were read:
  none names a moved file, so they need nothing. Declined: the whole suite and both snapshots
  are the whole-suite phase's; test_usability_loop's main builds read dev's committed tree and
  pass only once the move is committed; test_hooks' and test_levels' `sqlglot_composer/x.py`
  strings are made-up inputs that still hold. Outside Files, left for the maintainer:
  example_database/ (`__init__.py`, `executor.py`) imports `sqlglot_composer.describe`,
  `.refusals`, `.shared`, `.tables`, so nothing that imports it loads until it says `.core`;
  `.claude/workflows/phased-build.js` (and test_phased_build's copy of that line) imports
  `sqlglot_composer.engine`; docs/agents/standards.md and CLAUDE.md name the old paths; the
  Worked examples' tracebacks.
- Coordinator, 2026-12-20, on the first build's block: `example_database/`'s imports, the
  phased build's `_NEWEST_TESTED` line, CLAUDE.md and the standards now name `core/`. The
  Worked examples' tracebacks (`sqlglot_composer.refusals.GuardRefused`) are ticket 29's,
  unless a doctest fails on them here. Everything is committed as wip, so the tests that build
  main from the committed tree see the move. Resume at the whole suite.
- Fix phase, 2026-12-20: test_converting's SortArray check and test_example_gallery's
  `toolbox_docstrings` read core/*.py beside the top; `docs/main/examples.html` written again
  by `tools/example_gallery.py` (it prints `sqlglot_composer.core.refusals.GuardRefused`);
  standards.md's four paths now `sqlglot_composer/core/...`. Left, outside Files: 13 how-tos in
  `worked_examples/how_to/` expect `sqlglot_composer.refusals.GuardRefused:` (20 sites) and
  `sqlglot_composer.refusals.LoadRefused:` (8): each wants `.core.` added, then the how-to
  pages written again by `tools/how_to_page.py`. Faking the exceptions' `__module__` would hide
  the move, so it was not done.

## Answer

The 19 engine modules (calculations, clauses, conditions, describe, engine, hive_types, joins,
keys, kinds, lean_hive, refusals, run_values, script_tags, shared, stacking, tables, trees,
windows, writing) moved with `git mv` into `sqlglot_composer/core/`, unchanged; every public
name still imported from `sqlglot_composer`. The registry gains `CORE`, `CORE_FILES` and
`PATHS`; the import self-check, the export and `callers_frame` know `core/`. Tests changed only
in their imports and module-finding helpers; the how-tos' tracebacks name
`sqlglot_composer.core.refusals`. The whole suite passes at the pin and at 30.34.0 (memo
cleared, SNAPSHOT_WRITE=1, no snapshot line changed).
