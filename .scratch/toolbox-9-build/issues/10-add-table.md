# add_table

Type: task
Status: resolved
Blocked by: 08
Size: M

## Question

References and new_table as one action.

## Settled

Planning 07 Q2; B10; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `add_table("ops.job_events", query)` writes a source's file from the warehouse (DESCRIBE, SHOW PARTITIONS); `add_table("mart_dev.x")` one of the user's from the template, its logic to fill in.
- It prints the Decision lines waiting; a file that exists stops with OVERWRITE as convert does.

## Files

- `sqlglot_composer/onboarding/` (adding, and its __init__.py)
- tests

## Comments

- Coordinator: Files also include tools/toolbox_registry.py for onboarding/. Use sqlglot_composer.onboarding.add_table in the Project, per planning 07 Q8. Keep file writes, the overwrite check and archive reusable for 13. Record changes under B14.
- Tests phase used the Project on disk in `tests/test_add_table_9.py`. All 9 tests failed at the missing `sqlglot_composer.onboarding.add_table` import. Call `add_table("ops.job_events", query)` or `add_table("mart_dev.x")` from the Project or `admin/`, with `overwrite={"tables/mart_dev/x.py": "keep"}` or `"overwrite"` after a `FileExistsError`. The tests check the edited Template, printed Decisions, source metadata, refusals, archive, `admin/log.csv` and Lineage state.
- Coordinator widened Files to include `sqlglot_composer/project_9.py` for shared Project discovery and the Decision reader, and `tests/repo/test_pointers.py` for the coordinator's wave 6 line wrap.
- Implementation added `onboarding.add_table`. Ticket 13 can reuse `onboarding/files.py` for paths, per-file choices and archiving under `put_back_if_refused`. Each write logs the action and records Lineage. Unfilled Template names let the Decision reader list waiting lines, but Lineage cannot record those columns until the file imports.
- All nine test bodies passed. Three new refusal messages need the whole-suite snapshot run. Ruff, Project checks, registry, tree rules, offline policy and code audit passed. Manual checks covered rollback after a failed DESCRIBE, an unpartitioned source and two overwrites in one second.
- Coordinator widened Files to include `sqlglot_composer/tables_9.py` for one cache invalidation helper shared with `promote()`.
- Standards review response: renamed the archive action, logged query, saved file fixture and printed text. Made the path anchor check boolean and left the missing Database refusal to `table_file_path`. The Decision reader now substitutes only bare Template names where Python reports a syntax error. It recognizes `REGION = <REGION>` and leaves quoted text and comparisons unchanged.
- Spec review response: `keep` prints the existing file's pending Decisions. Before archiving, a Saved table name is checked against the Template's functions, Decision lines and imports. Overwrites and Promotion forget the written modules and remove only each file's own Python cache before reading Lineage. Tests cover a second Project lookup and a same-size column type change with cached bytecode.
- Review checks: all 69 nearby test bodies passed. Nine new refusal snapshots wait for the whole-suite run. Ruff, tree rules, registry, pointers, offline policy and code audit passed. A manual check kept a neighboring cache file intact and refused a redirected Python cache with the old source and cache preserved. Windows denied creating a symlink, so the check used Python's cache prefix.
- Wording fixes addressed stops 1 to 3 and 5 to 7 in the [beginner read](../reports/10-beginner-reader.md). The examples explain where to run the call, what the query function returns and what a Partition count means. The Saved table instructions cover the blanks beyond the printed Decisions and show how to check and export in the Workbench. The overwrite refusal explains the preselected "overwrite" and how to choose "keep" before rerunning. The name refusal explains Python keywords.
- Stop 4 stays with the user, as in ticket 08. Which Python values should `WRITE` take for a History table? The Template is unchanged.
- Wording checks passed for Ruff, tree rules, offline policy and code audit. All add_table test bodies passed. Nine refusal messages await the whole-suite snapshot run. A manual check confirmed that ops.class explains keywords, the overwrite warning precedes the rerun instructions, and the Workbench calls checked the finished table, wrote x.hql and recorded its column.
- The whole suite passed with exit code 0 on sqlglot 30.23.0 and 30.34.0. With `SNAPSHOT_WRITE=1`, each run added nine refusal messages to its own snapshot, `tests/snapshot/known.txt` and `tests/snapshot/known-30.34.0.txt` respectively.

## Answer

From the Project folder or `admin/`, import `add_table` from `sqlglot_composer.onboarding`.
`add_table("ops.job_events", query)` writes `tables/ops/job_events.py` from `DESCRIBE`
and counts Partitions with `SHOW PARTITIONS` for a partitioned source.
`add_table("mart_dev.x")` uses the Project's Saved table Template to create
`tables/mart_dev/x.py`. It prints the waiting Decision lines and leaves the logic to fill in.

An existing file stops the call with a per-file `OVERWRITE` choice. On rerun, `"keep"`
shows the existing file's waiting Decisions. `"overwrite"` archives the old file under
`admin/removed/` before replacing it. Each write updates `admin/log.csv` and the Lineage
state. Export the completed Saved table to record its columns.
