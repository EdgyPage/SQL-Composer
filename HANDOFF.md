# Toolbox 9 handoff · 2026-12-21

**Work stopped after wave 14.** The maintainer requested that the completed work
go to `dev` now and that all work on unfinished tickets be discarded. The last
verified build is `1fc57aaa` on `toolbox-9`. This handoff brings it into `dev`
earlier than the original plan for ticket 33. Use this point on `dev` as the
baseline if the maintainer commissions more work. No ticket is in progress.

The public Toolbox still reports **8.13**. The new modules live beside the 8.x
shell. There has been no version change to 9.0, release, or export to `main`.
Do not run a live Project migration from this checkpoint.

## What is included

The [build map](.scratch/toolbox-9-build/map.md) records the decisions for the
26 resolved tickets, 01 through 25 and 34. The [spec](.scratch/toolbox-9-build/spec.md)
and [tickets](.scratch/toolbox-9-build/issues/) give the acceptance criteria,
test evidence and open questions. The [reader reports](.scratch/toolbox-9-build/reports/)
record the wording choices that still belong to the maintainer.

- The new Project and table files, Decision lines, Scheduled runs, logs,
  Lineage, column changes and onboarding are in the development tree.
- [The standalone builder](demo/builder-9.html) opens Formula workbooks for
  editing. Python converts Hive and writes a drawing that the builder opens
  read-only. The HTML does not run Hive or Python.
- Tickets 23 through 25 implement the Upgrade for Projects from 8.10 through
  8.13. The 9.0 target was exercised on copies with a test version override.
  Scheduled run files stay at their original paths. Build and Run can stay.
  The Upgrade archives originals, combines the logs and records Lineage.

## Checks at the cutoff

The full merged suite passed on SQLGlot 30.23.0 and 30.34.0 with
`SNAPSHOT_WRITE=1`. Local checks used the Example database and a test
warehouse that retains writes. No live warehouse was used.

On five Project copies, 48 Saved table Hive files kept their original bytes.
Freshly generated SQL matched after the changed attribution header. The
Upgrade retained 202 historical log entries and added one action per Project.
Running it again changed no files. Ten Scheduled run checks included the
weekly notebook from all four supported versions, the daily loop from 8.13
and five runs from the in-use 8.10 fixture.

## What remains

Ticket 26 was discarded during review. **Start 26 from scratch** if work
resumes. The shipped Example projects remain on 8.13. No draft generator,
regenerated Example projects or new frozen fixtures were retained. Two
observations from the discarded trial still need independent regression tests.

1. Project Lineage omitted Scheduled runs and the Prod tables they wrote.
   Check the run list passed by `files_lineage()` and verify the exported page.
2. `SavedTable.promote()` recorded Lineage but omitted the promotion from
   `admin/log.csv`. Verify the action and target table under B14.

| Open tickets | Remaining work |
| --- | --- |
| 26 | Rebuild the two Examples and their generators with Dev and Prod tables and catch-up loops. |
| 27 | Freeze the original 8.13 Examples from `85e5205c` and automate the three Upgrade acceptance checks. |
| 28 | Retire the old shell and working names. Obtain explicit version approval before editing `version.txt`. |
| 29–31 | Update the tutorial, pages, glossary, change notes and Copilot material. |
| 32 | Run the evaluations. |
| 33 | The requested early merge does not complete the usability round, remaining integration or release checks. |

Keep every table external. A drop purges both data and metadata. Never drop
a table or Partition to change columns. Changes to Saved tables go through
Project actions that log themselves and record Lineage. An Upgrade must never
move, rename or remove a file under `scheduled_runs/<name>/`.
