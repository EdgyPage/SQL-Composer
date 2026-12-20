# The build order, and what ships as 8.13

Type: grilling
Status: resolved
Blocked by: 09, 10

## Question

In what order is Toolbox 9 built (the engine into `core/`, the one file per table, the
objects and `onboarding/`, the loop, the builder, `to_9`), and does any part ship first as
8.13 on today's layout, such as the loop helpers (06) or the builder writing a Formula
workbook, so the user has them before the shell is rewritten (08)? Which phases make the
Toolbox 9 spec's tickets?

## Answer

Grilled 2026-12-19 (the user: "all as you said, 8.13 approved").

- **8.13 first, on today's layout** (Q1; the raise approved by the user): the loop helpers
  (`earliest_partition`, `latest_partition`, `today_in`, `days_between`, `as_of`) and each
  run's CSV Run log, so the user's 8.12 Scheduled runs can catch up before 9. The builder
  waits for 9, as its door (10) and its shapes (05) are 9's. 8.13 ships its Upgrade step and
  frozen Example projects as every raise does.
- **9 built on a branch, `toolbox-9`** (Q2): its CI added to `dev.yml`'s branches, the nightly
  unchanged; dev keeps 8.13 and any 8.x fix, merged forward into `toolbox-9` as each lands;
  `toolbox-9` merges into dev only once `to_9` and the docs pass.
- **The phases, each green before the next** (Q3):
  P1 the engine into `core/` with its tests, `check_folder` and the version hash list walking
  subfolders; P2 one file per table, a folder per Database, `Table`, `SavedTable`, `Project`
  and the workbench notebook; P3 `schedule/` (the loop section, Run logs, their collating
  notebook, 8.13's helpers moved in); P4 `onboarding/` (`add_table`, convert with OVERWRITE,
  `compare`, the workbook path, promote, the change actions); P5 lineage on the new layout,
  each table drawn as shapes; P6 the builder page, written from the conversion's tables,
  opening workbooks and drawings, with 09's two tests; P7 `to_9`, the Example projects remade,
  8.12's frozen in `tests/upgrade_from/`, the old shell deleted; P8 the README tutorial,
  how-tos, gallery, the Copilot files cut and rewritten, a usability round. P3, P4 and P5 are
  one wave after P2; P6 starts after P1 beside them (its drawings after P5). The old shell
  stays beside the new until P7.
- **To the spec** (Q4): the Toolbox 9 spec written with `/to-spec` from this map's decisions,
  its tickets cut per phase in a fresh build map, `.scratch/toolbox-9-build/`; 8.13 gets its
  own small map. This planning map closes with the spec.
