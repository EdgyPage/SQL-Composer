# ORC or PARQUET, by the user's choice

Type: task
Status: resolved
Blocked by: 45
Size: M
User-facing: yes

## Question

The user, 2026-12-23: "make sure we can save as ORC or PARQUET". The engine takes `stored_as="ORC"` or
`"PARQUET"` and keeps a script's `STORED AS`, but a table 9 adds, converts from a query or a
workbook, or opens from the builder becomes ORC without a word.

## Settled

- `admin/databases.py`'s `DEV` and `PROD` take `"stored_as"`, `"ORC"` or `"PARQUET"`, the format of each new
  table 9 writes a file for. Left out, it is ORC, as today, so no Project needs an edit. Another value
  is refused, naming the two.
- Every Saved table's file 9 writes says it, `stored_as="ORC",` or `stored_as="PARQUET",`, with a short
  comment that the other is allowed: `add_table`, `convert`, `convert_workbook`, the builder's table and
  the Saved table Template. A script's own `STORED AS ORC` or `PARQUET` wins over the setting. A script's
  other format, such as `TEXTFILE`, can't be written: the setting's is used and the report says so.
- A table promoted keeps its dev file's format. An upgraded table keeps the one it had.

## Done when

- The above, each with its test, both formats run through create, write, export, compare, promote,
  `check(query)`, a column added by `change_column`, and an Upgrade, with the CREATE checked.
- For PARQUET, `change_column(..., remove=True)` works; for ORC it is refused, as ticket 38 has it.
- Where the format was changed in a file after the table was created, `check(query)` and `create(execute)` say the
  warehouse's table has the other format and what to do; nothing drops or converts a table.
- The onboarding notebook and `help(SavedTable)` say how to choose. The Example projects show one Parquet table.

## Files

- `sqlglot_composer/onboarding/`, `project_databases.py`, `project_templates.py`, `project_9.py`
- `sqlglot_composer/tables_9.py`, `builder_open.py`, `builder_page.py`
- `tools/example_project.py` and its sources, `example_projects/`
- their tests

## Comments

- **Tests phase.** `tests/test_stored_as_9.py` (new), one test added to `tests/test_example_projects.py`, and `tests/test_project_check_9.py`'s `test_check_with_query_describes_the_source_tables_and_not_the_saved_ones` changed and renamed, as `check(query)` now sends DESCRIBE FORMATTED for each Saved table; the seam is a started Project on disk through `add_table`, `convert`, `convert_workbook`, `compare`, a table's own actions, `change_column`, `check(query)` and `to_9`, and what they write, send and print. Already passing, kept as guards: ORC through create, write and export, both formats through `to_9` and through `change_column` adding a column, and `database_settings` giving the setting. Taking a column out of a Parquet table is already tested in `tests/test_change_column_9.py`. Readings to confirm: `create(execute)` reads nothing from the warehouse, so it knows the created format only from the CREATEs in `admin/log.csv` (the first that didn't fail since the last DROP) and says nothing of a table the log doesn't hold; `add_table` for a table of the Prod Database takes PROD's setting; a table not created yet is not a finding of `check(query)`. Left open, no test: `"stored_as"` given in DEV alone, which today's rule refuses, naming PROD.
- **Implementation.** The format is read by `project_databases.file_format_of`; `add_table` fills it in the Template's `stored_as="<STORED_AS>"` line (added when a user's own Template lacks it), and `convert`, `convert_workbook` and the builder's workbook share `_ConversionTable.definition`, so `builder_open.py` and `builder_page.py` needed no edit. `check(query)` and `create(execute)` share `tables_9.other_format_line`. Choices: `STORED AS INPUTFORMAT '...'`, as SHOW CREATE TABLE prints it, counts as ORC or PARQUET by its class; `check(query)` reads each Saved table's file afresh, names a warehouse format that is neither too, and says when a DESCRIBE fails for another reason than a missing table; `"stored_as"` in DEV alone stays refused, and `admin/databases.py`'s text says to add it to both; `mart_dev.job_notes` is the Parquet table. Converting again over a table takes the setting, not the format its replaced file gave. Outside Files, by their tools: `docs/main/example_projects.html` and `docs/main/examples.html`. The tests phase's tests pass but for snapshot errors, left for the whole-suite phase.
- **Review fixes.** `_ConversionTable.scripts_format` gives one text and takes ORC and PARQUET from `converting.created_storage`; `how_to_keep_it` is named; `create(execute)` says the format comes from `admin/log.csv`, sends the user to `project.check(query)` before acting on it, and says for every table that `check(query)` compares the format; `project_9.with_stored_as` reads a user's own Template as Python, so a comment or a call on one line no longer loses the format; one with no `location=` is left as it is, as a table with `stored_as=` needs one.
- Declined in part, one reader of `STORED AS`: `converting.py` is outside Files and `conversion.py` may not import sqlglot, so the pattern stays for what `created_storage` doesn't report (another format's name, `INPUTFORMAT`).
- Declined, one replay of failed sends: the shared function belongs in `project_log.py`, outside Files.
- Declined, `create(execute)` reading the warehouse: `execute` returns no rows, so only `check(query)` can.
- Declined, `to_9` adding the `stored_as=` line: `upgrades.py` is outside Files, Settled asks an upgraded table only to keep its format, and it does.
- **Wording phase.** The beginner reader's report is [51-beginner-reader.md](../reports/51-beginner-reader.md), as given but for its local path, written `<user folder>`. Fixed: 2, 3, 6, 7, 8 and 9; in 1, the warning is a sentence of its own before the calls; in 4, `check(query)` is said once when the formats differ; in 5, that printout says what `project` is. The Example projects, `docs/main/example_projects.html` and `docs/main/examples.html` were written again by their tools.
- For the user, from that report: 1, whether the recipe says that a history table's write gives back only the days it names, so each day must be written again, and how; 4, whether `create(execute)` leaves out "Next, ... write(execute)" when the formats differ, and whether an ordinary create says less about the format; 9, whether the `stored_as=` comment says to choose before `create()`.
- **Fix phase.** No code or test changed: none of the failures comes from this ticket's code. The `ModuleNotFoundError: tables...` failures, both of `tests/test_lineage_on_9.py` and `broken_days` come from `tests/test_copilot_files.py`'s Project staying on Python's import path; they fail again after that file in one process, and pass with the fixture `c947e900` adds to `tests/conftest.py`. `test_every_name_a_scenario_lists_is_on_main` is what `1884e4c8` fixes in `tools/usability_scenarios/`. Both commits are on `toolbox-9`, not in this branch, and it merges without a conflict: merge it before the snapshot is written, so no text of the wrong Project gets in. `test_a_prepare_waits_for_the_caches_lock...` passes alone: Windows refused making a folder just being removed, in `tools/usability_loop.py`'s `hold_the_cache`, which this ticket doesn't touch. Every other failure is text the snapshot doesn't know, left for the whole-suite phase.
- **Docs phase.** The coordinator's changes came first: `"stored_as"` may be given in DEV or PROD alone (ORC where it is left out), which replaces the refusal the notes above record; each file's comment says to choose before `create()`; `create(execute)` leaves out "Next, ..." when the formats differ; the recipe says a write that fills only some days gives back those days alone. `tests/test_stored_as_9.py` and `tests/test_database_settings.py` now hold all four. The first imports `recording_query` from `tests/standing_in.py`, as `sending` was taken out of `tests/test_compare_step.py`. Brought up to date, outside Files: `docs/clean-branch-readme.md`; how-tos 06, 07, 08, 09, 18, 20, 21, 26, 29, 30, 33 and 34 (20 and 30 say how to choose); Copilot sources 06 (rule R11) and 22. File 06 sits just under its limit, so its wording was shortened, C4 went into C3, and `project.table(name)` and `project.new_block(name)` left its names list, as W2 and R9 show them. By their tools: `copilot/`, both Example projects, and `docs/main/`'s `example_projects.html`, `examples.html` and `how_to.html`. In `tests/repo`, the docs, Copilot, Example project and `_9` tests, 3,507 passed, 1 was skipped and none failed; the 119 errors are all text the snapshot doesn't know, left for the whole-suite phase.

## Answer

"stored_as" in admin/databases.py's DEV or PROD, ORC or PARQUET, is the format of each new Saved table, ORC where it is left out. Each table's file says its own, and a script's STORED AS ORC or PARQUET wins; another format is named in the report. A promoted or upgraded table keeps its format. project.check(query) compares the file with the warehouse and create(execute) with the log, and each says what to do; nothing drops or converts a table. The README, how-tos 20 and 30 and Copilot file 06 say how to choose; mart_dev.job_notes is the Parquet example.
