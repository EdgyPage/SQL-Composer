# The onboarding notebook

Type: task
Status: resolved
Blocked by: 10, 15, 16
Size: S

## Question

`admin/onboarding.ipynb`, and onboarding kept apart.

## Settled

B10; planning 07 Q8; the spec, `.scratch/toolbox-9-build/spec.md`.

## Done when

- `admin/onboarding.ipynb` as B10, written by `project.start()`.
- `tools/toolbox_registry.py` holds that nothing outside `onboarding/` imports it.

## Files

- `sqlglot_composer/project_templates.py` (the onboarding notebook)
- `tools/toolbox_registry.py`
- tests

## Comments

- Coordinator: Files include project_9.py, project_templates.py and the registry and checks. Start and repair admin/onboarding.ipynb per B10, independent notebook cells and the link to the local builder. No onboarding imports in daily Toolbox code. Use the real actions now provided by 10 and 13 through 16. Preserve existing user files. Include a real notebook test. Each action must run in a fresh kernel with only that cell edited for its example and connection as needed. Share the common setup when generating cells, keep warehouse writes out. Explain where the results go, reuse per-file OVERWRITE. Ticket 10 already installed a registry check against outside imports. Exercise it and cover a gap only if there is one, avoiding a second check.
- Red (17): All five tests in `tests/test_onboarding_notebook_9.py` fail because
  `project_9.start()` leaves out `admin/onboarding.ipynb`. They run the chosen cell alone
  from admin/ through `run_admin_notebook` with the Project's warehouse connection filled in
  where needed. The existing registry tests for the Toolbox and forbidden onboarding imports
  both pass. No extra registry check or outside files needed.
- For the example cells the tests use `add_table("ops.job_events", query)`, a conversion
  named `slow` reading ops.job_events with `OVERWRITE = {}` passed as `overwrite=OVERWRITE`,
  `convert_workbook("drawing.xlsx", database="ops")`, and a comparison naming
  `mart_dev.slow` (edited to a previously converted table). Use the usual connection
  placeholder and a Markdown link to `builder.html` beside the notebook. The tests check
  both per-file answers, the builder's workbook, the comparison report and a second start
  after removal or edits. The sample inputs were checked against the four public actions.
- Implementation (17): `project_9.start()` installs and repairs `admin/onboarding.ipynb`
  alongside the workbench and keeps existing files. Each action runs alone. Only the
  generated cells import onboarding. The builder link is local and the workbook cell
  uses the workbook's samples offline. The other examples use only `query` to read the
  warehouse. The three actions that make table files pass their own per-file `OVERWRITE`.
- Regenerated `docs/main/examples.html` with `tools/example_gallery.py` for the startup help.
- Notebook and admin assertions passed. The whole-suite phase needs the new startup
  and repair reports, overwrite refusal and example Hive in the snapshots. No snapshots
  changed here. Ruff, standards, offline policy, code audit and both existing registry
  checks passed. The registry already enforces the boundary, so it needed no edit.
- Spec review (17): Clean. No findings against Done when or B10.
- Standards review (17), 1: The opening now says when to connect and which actions
  use `OVERWRITE`. Comparing a table updates its report without a prompt.
- Standards review (17), 2: The workbook cell introduces sample rows in Excel Tables
  and the three ways a Formula workbook can describe calculations.
- Standards review (17), 3: The comparison cell imports `project_9` from
  `sqlglot_composer` and calls `project_9.Project("..")` until ticket 28.
- Standards review (17), 4: The overwrite test names `drawing_path` and `hive_path`
  and keeps both file checks.

- [Beginner report](../reports/17-beginner-reader.md), stops 1 to 5. Startup now
  points to the connection in the add_table cell. Conversion uses only DEV. The
  notebook explains the warehouse folder in location_root, the Python file made
  offline, the SQL in hive and the Python function passed as query.
- Stop 6. For a converted table, the notebook points to the workbench to check
  Decisions, review the create and write Hive and preview rows. Only an existing
  Dev table can use table.write(execute) for an intended, reviewed write. Skip the
  write if the rows are there. The example write replaces all rows in mart_dev.slow.
- Coordinator follow-up for stop 6. No Project action creates the Dev table in the
  warehouse. table.hive() displays create() and table.write(execute) runs only the
  writes. The notebook stops at preview for a missing table. A logged creation action
  that records the Lineage state under B14 needs separate work.
- Stop 7 remains for the user. The Worked example's dt and PARTITION wording is
  outside this ticket. No Worked example changed.
- Regenerated docs/main/examples.html with tools/example_gallery.py for the revised startup text.
- Ruff, standards, offline policy and code audit passed. Notebook, admin and gallery
  assertions passed. The only errors were snapshot checks for the startup and repair
  reports, overwrite refusal and example Hive. Snapshots await the whole-suite phase.
- Both full suites passed with exit code 0 and `SNAPSHOT_WRITE=1`. The run on sqlglot
  30.23.0 refreshed `tests/snapshot/known.txt` and the run on 30.34.0 refreshed
  `tests/snapshot/known-30.34.0.txt`.
- After the wording changes, the coordinator ran each action cell in an isolated
  Python process with a copied Toolbox. All four passed, including comparison,
  using the Example database and the `01_formulas.xlsx` workbook.
- Ticket 28 follow-up for stop 6 under B14. The first warehouse `CREATE` needs
  a Project action that records the change in `admin/log.csv` and the Lineage
  state. The user still decides whether to change the Worked example in stop 7.

## Answer

Running `project.start()` creates `admin/onboarding.ipynb` if it is missing and
preserves edits to an existing notebook. Each action runs in a fresh kernel.
You can add a source table, convert Hive, convert a Formula workbook from the
builder or Copilot, or compare a converted table with rows already in Dev.
The notebook links to the local `builder.html` and asks which existing files
to overwrite. The existing registry check keeps imports of `onboarding` out
of the rest of the Toolbox.
