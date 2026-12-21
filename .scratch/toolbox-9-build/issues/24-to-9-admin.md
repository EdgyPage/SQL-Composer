# to_9: admin/

Type: task
Status: resolved
Blocked by: 23
Size: M

## Question

The second part of the Upgrade.

## Settled

B11; planning 08 Q3; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- The Workflow notebooks, `registry.csv`, the per-Database references files and the single-call admin notebooks moved to `admin/removed/`; `sent.csv` and `admin_log.md` into `admin/log.csv` (B11); the workbench, onboarding and builder written.

## Files

- `sqlglot_composer/upgrades.py` (to_9, admin)
- tests/test_upgrades.py

## Comments

- Coordinator: Files include upgrades.py and upgrade helpers, project_9.py, related shared Admin logging and tests. Preserve B11 and B14, including ordinary user changes to notebooks, earlier archives and log entries with multiline Hive. Keep user files, migrate original logs once, and skip or preserve pre-existing new-format files without clobbering them. Supply the new start files, workbench, onboarding and builder. Keep 8.13 active until 28. Exercise copies of on-disk Projects. Do not modify Scheduled runs. Split the preparation and writing of the table and admin changes as needed to preflight all targets and keep one rollback boundary. Leave an obvious seam for the Scheduled runs and final state recording in 25. Preserve existing Lineage history. Include superseded Templates, run_logs.ipynb and old conversion batch folders with the retired Workflow and admin files. Archive originals before writing the current Templates. Preserve unrelated user notebooks, databases.py, warehouse.py and all existing Lineage. Carry the full history of both files once, in time order, including each table, script, result and multiline entry, so the Lineage difference still finds the old sends. Verify the current start files work after the Upgrade. Reuse 9 start and log writers.

- Coordinator. Include the remaining generated files of old tables and references so that every such file arrives in the 9 layout or admin/removed/ (map Notes, 27, planning 04 Q4, B6). Carry references/reference_sheet.csv and each table's .hivevars byte for byte to 9's existing paths (tables/reference_sheet.csv and beside the table's Hive), archiving the originals and protecting occupied targets. Archive retired conversion and old table Lineage outputs under the Upgrade archive with their original paths. Preserve unrelated user files, admin/lineage and old archives. Use the table plan to identify a table's old folder and share the file handling. Include project_files.py and any focused helpers needed.

- RED. All 17 new cases in tests/test_upgrades.py fail as expected on 23. The starter,
  intermediate and in-use copies reach 8.13, then call to_9 directly. Missing archives,
  start files, Reference sheet and Hivevars, a lost Lineage write, one retained log row
  instead of twelve, and absent refusals expose the work for 24. The old Admin log can
  hold a heading inside fenced Hive. Keep same-second repeats and compare parsed times
  across both timestamp formats. A locked sent.csv exercises rollback across the step.

- Coordinator. Include lineage/lineage_difference.py and a focused regression for historical sends. A 9 log timestamp with T sorts after every 8.x timestamp with a space on the same day. Compare the actual times to find the first send after a change, including a send in the same second, and display the timestamp as recorded.

- Implementation. to_9 plans the tables, exports, archive, merged history and start files
  before one put_back_if_refused block. Ticket 25 can prepare Scheduled runs before that
  block and write them and the final Project action and Lineage state inside it. The public
  steps and version stay at 8.13. Admin log entries are actions. Only sent.csv supplies
  historical sends. Existing log.csv is archived when merged. Conversion inputs are matched
  to paths in batch.md. Added regressions for those inputs and same-second Lineage sends.
- Registered upgrade_admin.py in tools/toolbox_registry.py. Ruff passed. The focused Upgrade,
  Project, Lineage, standards, registry, offline and audit run had 472 passed and eight
  snapshot teardown errors, all new refusal messages. Leave snapshots for the suite phase.

- Coordinator. Include project.py to share the existing check for a Conversion batch folder with the Upgrade. Keep one helper in a shared module, with no new private seams.

- Nearby fix. project.check() and the Upgrade now use project.batch_folders. Only the
  Upgrade includes a batch with just stopped.json. On an 8.13 starter copy, to_9 archived
  active, finished and stopped batches and left files directly in finished/ and an
  unrelated folder alone. Ruff passed. The focused run had 338 passes, including dead
  code, standards, offline policy and audit, and the same eight snapshot teardown
  errors for new refusals. Leave those snapshots for the whole suite.

- Coordinator. Include the log reader in onboarding/comparison.py and related tests. Share the handling of long Hive fields across readers of admin/log.csv and restore the previous CSV field size limit after reading. Allow an Upgrade launched from the old Upgrade notebook to finish even when its directory is in use.

- Spec S1. Cleanup keeps the working folder and its parents. From the old Upgrade
  notebook's folder the step archived the notebook, kept that folder usable and
  installed the workbench.
- Spec S2. The Upgrade, Lineage and comparison open the Admin log through
  project_files.open_csv_log. It restores the prior CSV field limit in a finally
  block. Tests carried Hive longer than 150,000 characters from both admin_log.md
  and an existing log.csv, found the send after it and compared a table. Damaged
  logs also leave the limit unchanged.
- Spec S3. The Upgrade archived daily.sql by its recorded path in batch.md. It
  left daily.sql.bak and a file mentioned only under Tables in place.
- Spec S4. Both Lineage filename forms require a numeric date and time. The
  Upgrade archived HTML and Markdown previews with and without a scripts commit,
  and left similarly named notes in place.
- Standards D1. Conversion inputs come from paths in the batch description.
  The Upgrade no longer classifies scripts and workbooks by extension.
- Standards D2. Renamed the refusal to _refuse_damaged_log.
- Standards D3. The heading refusal lists the expected columns with in_words.
- Standards D4. The Upgrade and tests call Admin log data log_rows and
  admin_log_text. The start helper describes earlier entries.
- Standards D5. The Lineage assertion now checks first_written is not None.
- Standards D6. Renamed the test helper to _run_to_9 since it runs the whole step.
- Review fix checks. Six regressions reproduced the failures and now pass.
  Ruff passed. The nearby run had 561 passes, including startup, Templates,
  rollback, standards, offline policy and audit. The eight snapshot teardown
  errors cover five damaged logs and three collisions. Leave the snapshots
  for the whole suite. The version remains 8.13.

- [Beginner reading](../reports/24-beginner-reader.md). All six findings addressed.
- Reader 1. An entry ending after the Call now asks for the Script and Result
  lines. A missing heading detail, Call or Result has its own explanation.
- Reader 2. The refusal distinguishes a link from a file in place of a folder.
  It tells the user how to keep the link and copy any Project files it points to.
- Reader 3. The refusal gives the expected column order. The user can move an
  unrelated file aside or check a Toolbox log against a backup and repair it.
- Reader 4. The checklist names each archived file replaced at the same path
  and says the combined Admin log keeps existing entries, oldest first.
- Reader 5. The checklist explains multiple names in one cell. Imported action
  rows can name tables only read. Imported sent rows list tables written.
- Reader 6. The closing backticks belong on their own line in the log after
  the Hive. The refusal shows how many the opening line calls for.
- Wording checks. Ruff passed. Upgrade, standards, offline and audit tests had
  291 passes and ten snapshot teardown errors, all for the new refusals
  (six log cases, one simulated link and three collisions). The whole-suite
  phase will write the snapshots.
- Whole suite. Both sqlglot 30.23.0 and 30.34.0 runs exited 0 with 11,948 passed
  and three skipped each. The ten new refusals now have snapshots.
- SNAPSHOT_WRITE=1 added ten entries to tests/snapshot/known.txt on sqlglot 30.23.0.
- SNAPSHOT_WRITE=1 added ten entries to tests/snapshot/known-30.34.0.txt on sqlglot 30.34.0.
- The coordinator checked five Project copies independently. All 202 earlier log
  rows and 48 exports survived the Upgrade.

## Answer

`to_9` archives the Workflow and single-call admin notebooks, `registry.csv`,
per-Database references, superseded Templates and retired Conversion and Lineage
files under `admin/removed/`. It uses `start()`'s writers for the workbench,
onboarding, builder and current Templates. It carries the Reference sheet and
Hivevars byte for byte and keeps existing Lineage history and earlier archives.

The Upgrade archives the original logs and combines calls from `admin_log.md`
and sends from `sent.csv` with existing `admin/log.csv` entries, oldest first.
It keeps multiline Hive and repeated entries in the same second. Lineage can
find earlier sends across both timestamp formats.

The table and admin changes share one check of the destinations and one rollback.
Ticket 25 will handle Scheduled runs and record the final Project action and
Lineage state. The active Upgrade steps still end at 8.13.
