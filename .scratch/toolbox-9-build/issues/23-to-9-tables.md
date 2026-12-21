# to_9: each table into its file

Type: task
Status: resolved
Blocked by: 07, 08, 09, 12, 17, 21, 22
Size: L

## Question

The first part of the Upgrade.

## Settled

Planning 08 Q3; B1, B5; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `upgrades.to_9`, after the steps to 8.13: each Table reference and its Table notebook's logic cell into `tables/<db>/<t>.py` (B1), the `.hql` carried; a Table notebook's other code cells the logic uses carried, the rest kept in `admin/removed/`; each `SEED` line kept there (B5).
- The steps before 8.10 deleted.

## Files

- `sqlglot_composer/upgrades.py` (to_9, tables)
- tests/test_upgrades.py

## Comments

- Coordinator: Files include upgrades.py, focused helpers if needed, Project entry points and covered tests, registry and repo checks for retired versions. Upgrade only from a recorded 8.10 onward. Keep steps to 8.13, remove older steps and only tests of unsupported versions. Preserve general Upgrade safety and refusal coverage. Leave frozen Projects untouched. Exercise to_9 directly on copies. Keep 8.13 active, defer the version switch to 28. Do not label a Project 9 after a partial migration. Retain all original bytes under admin/removed/ before retiring or rewriting files. Handle database and table names, aliases and imports, Building blocks that import references, authored logic and its helpers, source and Saved tables, Script tags and late Run values, and carried Hive. Check for destination collisions before changing anything. Preserve B14 tracking and never execute arbitrary notebook cells or send anything. Leave admin cleanup to 24 and all Scheduled run edits to 25. Include project.py to refuse missing and unsupported versions, the existing upgrade how-to 28 and the generators/tests directly affected by removing the steps before 8.10. Keep a working real upgrade example from a supported version. Preserve test intent when rebasing from a retired version. Document any change outside the primary files. No misleading version marks, frozen fixture changes, or edits to historical records.
- RED: tests/test_upgrades.py runs the steps through 8.13 on copies of the 8.12 starter and in-use 8.10 Projects, then calls to_9(Upgrade) directly. It imports the resulting files, builds Hive, checks aliases, Building blocks, Script tags on two days, helper cells, untouched original bytes, no warehouse calls and collisions. The six cases reach the missing to_9. Seven floor/refusal cases fail on the old 7.1 behavior. General checks now use supported versions and include a stopped step. Twelve snapshot differences await the whole suite. Keep _upgraded, _upgraded_to, _checklist and STEP_8_10 when trimming the retired tests.

- Coordinator. Include the shared Script tag Decision naming rule and its existing conversion caller, with no new imports of onboarding. Include the Upgrade journey, the H2 scenario generator and the matching H2 scenario definition to start from 8.10. Keep the tasks equivalent and change no evaluation results.

- Coordinator. Include the paragraph and example of the supported Upgrade floor in docs/clean-branch-readme.md and any tests of that excerpt. Keep the rest of the tutorial for 29.

- Implementation. Only 8.11, 8.12 and 8.13 remain in STEPS. project.py requires a recorded 8.10 or later and drops the retired steps' unused helpers. to_9(Upgrade) plans and archives table files and changed Building blocks without importing the Project or advancing its version. The helper upgrade_tables.py is listed in tools/toolbox_registry.py. Admin, logs and Scheduled runs remain for 24 and 25.
- project_9.py and onboarding/conversion.py share Script tag Decision names. Run values use script_tag_function as run_value. Tests run the two days from period_close, keep Table annotations and future imports, and refuse ambiguous local names and archive collisions.
- tests/repo/test_no_retired_name.py keeps its retired list. tests/journeys/test_workflow_journeys.py uses an edited 8.12 Template. tools/usability_scenario_files.py and tools/usability_scenarios/H2/scenario.json use the 8.10 Starter and keep H2's Database task.
- Updated the supported floor in docs/clean-branch-readme.md and how-to 28. Regenerated docs/main/examples.html with tools/example_gallery.py and docs/main/how_to.html with tools/how_to_page.py.
- Verified on copies of Starter and Intermediate at 8.10 and 8.13 and in-use 8.10. All 73 files import, all 48 .hql files match byte for byte and all 48 fresh exports match after their header. Focused assertions, Ruff, offline, code audit, tree and dead-code checks passed. Snapshot teardowns await the whole-suite phase.

- Nearby fix. Imports in Building blocks avoid local names, including parameters and loop variables. A Database read without a table name stops the Upgrade before it writes and names the file, line and direct access to use. The tests cover three import forms and restoration of the in-use Project when removal of the twentieth original file fails.
- The README now says where the Upgrade writes checklists. How-to 28 keeps a note in an edited Scheduled run Template while clearing a real Upgrade mark. Regenerated docs/main/how_to.html with tools/how_to_page.py.
- Both previous failures, the Upgrade assertions, Ruff, tree, offline and code audit checks passed. The focused run still has 30 snapshot teardown errors for the whole-suite phase.

- Coordinator. Include onboarding/comparison.py for its direct call to the shared Decision tag function.

- Spec review S1. The Upgrade takes helper values from before # logic. A later trial assigning the same name stays in the archived notebook. A function used by the logic can still be defined below it. The regression checks the Hive and a trial calling query.
- Spec review S2. If a helper changes across statements, the Upgrade asks for one final definition before # logic. Tests check append, indexed and augmented assignments and an assignment inside an if. Each refusal leaves the Project unchanged.
- Spec review S3. An import with the destination table's name would be overwritten. The Upgrade asks for a different import name with as before writing any file.
- Spec review S4. Check top-level imports of planned tables and Building blocks before writing. A loop through the table stops the Upgrade and names the chain. Tests include a second Building block between the table and the old Table reference.
- Spec review S5. A Database star import expands to the exact tables listed in its __all__, read as Python text. A regression checks that a reference omitted there stays out.
- Standards review D1. Imports of whole Table references and Database imports share the choice of a free name. A parameter named ops__jobs now keeps its value.
- Standards review D2. project_9.py renders the escaped Script tag and the TAGS dictionary for the Upgrade and Conversion. onboarding/comparison.py uses the same tag spelling.
- Standards review D3. Functions that change the edits or reserve a name start with a verb. Script tag Decisions use a local copy of the names already taken.
- Standards review D4. Edits use ast.stmt or ast.expr for each key with source positions.
- Standards review D5. The test step that always raises now returns NoReturn.
- Standards review D6. How-to 28 covers a missing, blank or invalid version file and the installed Toolbox's upper limit. Regenerated docs/main/how_to.html with tools/how_to_page.py.
- Standards review D7. Both tests of Database imports use the same three cases.

- [Beginner reading](../reports/23-beginner-reader.md) 1. The project.upgrade example starts a Project in an empty folder and shows that it needs no Upgrade. The prose gives the steps for an existing Project. Regenerated docs/main/examples.html with tools/example_gallery.py.
- Beginner reading 2. The README checks the Project's version before replacing the Toolbox and says when to use the 8.10 download first.
- Beginner reading 3. The refusal gives the backup instructions first for an invalid version and limits the 8.10 instructions to versions before 8.10.
- Beginner reading 4. How-to 28 says before the first check that open Decisions about a table's kind or Seed can wait until Promotion.
- Beginner reading 5. How-to 28 labels the practice steps and explains why the saved 8.13 Template plus the note keeps the new cells and the edit. Regenerated docs/main/how_to.html with tools/how_to_page.py.
- Beginner reading 6. The refusal asks you to check and move what is at the one occupied path it names.
- Beginner reading 7. The refusal shows how the dot in ops.jobs becomes two underscores in references/ops__jobs.py.
- Beginner reading 8. The upgraded file says where to replace None, when the Script tag function runs and why the logic imports run_value again.

- Whole suite on sqlglot 30.23.0 passed with exit code 0 and `SNAPSHOT_WRITE=1`, updating `tests/snapshot/known.txt`.
- Whole suite on sqlglot 30.34.0 passed with exit code 0 and `SNAPSHOT_WRITE=1`, updating `tests/snapshot/known-30.34.0.txt`.

## Answer

After the steps through 8.13, `upgrades.to_9` combines each Table reference,
its Table notebook's logic and the helpers it uses in `tables/<db>/<t>.py`.
It updates Building block imports and copies each `.hql` byte for byte.
The original files in `admin/removed/` keep every notebook cell and `SEED` line.

The step checks destinations and imports before writing, restores the
Project if a write fails and runs no notebook code. It leaves Scheduled
runs and the Project version alone. The active Upgrade requires a recorded
version from 8.10 through 8.13 and keeps only the steps to 8.11, 8.12 and
8.13. Ticket 28 owns the switch to 9.

Both full suites passed with `SNAPSHOT_WRITE=1` on sqlglot 30.23.0 and
30.34.0.
