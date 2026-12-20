# Toolbox 8.12: Copilot steered to Convertible Hive, and convert that stops before it overwrites

Label: wayfinder:map

The user (2026-12-18), on 8.10 at work: "I then want to implement a copilot files update
that's purely a behavior steering design. Every time I use Copilot at work, it does some
fuckass shit that wastes my fucking time. I just went through a convert workflow ... and the
code I was given to convert that Copilot made explicitly for the workflow did not have aliases
in the column names that that means I have to start over again and correct stupid shit by hand
across multiple files. I also want to be able to assess file conflicts on newer builds in the
admin workflows so I can simply redo a build of a file on a same project with slightly
different sql and be given a set of decisions in the workflow to overwrite existing files to
support the 'fresh start' of a similar toolbox conversion with the same underlying reference
tables. This is easier to manage than state management in project memory about all the files
associated to a project name, just trust the over to overwrite with clear and explicit
warnings."

Built after `.scratch/build-and-ci/`, by its phased build. Main goes from 8.10 straight to
8.12 (Q2): 8.11 is never exported alone.

## For you, in short

1. **Copilot writes Convertible Hive.** Every column named, the final SELECT in the target's
   column order, no `SELECT *` from a Staging table, each Staging table written before it's
   read, unless you say "plain Hive". A Metric request asks your chatbot for the same.
2. **Copilot stops wasting your time.** It changes only what you asked, line for line; it puts
   the code first and at most three sentences after; a fix keeps what already worked.
3. **Convert stops before it overwrites anything.** Run again over files that exist, it writes
   nothing, lists every conflict in the batch, and prints an `OVERWRITE = {...}` to paste.
   Answered, it archives each old file to `admin/removed/` and writes the new one. A finished
   batch's name can be used again this way.
4. **A column with no name is a Decision.** Where convert would make `_c0`, it proposes a name
   from the expression; your answer names it everywhere convert writes it.

## Notes

### What 8.11 does today (dev at f911b63e)

- **Convert run again** (`project.convert`, `sqlglot_composer/project.py:3840`;
  `_convert_batch`, 4376; `_BatchFiles`, about 4130): a file convert last wrote and nobody
  changed is written afresh; one changed since, or another batch's, is kept, and the new one
  goes to `admin/workflows/convert/<batch>/fresh/` (`FRESH`, 4087), which `check()` names
  (about 3545). `overwrite=True` writes over every file, each old one archived to
  `admin/removed/` first: one switch for the batch, no list. Hashes are in the batch's
  `written.json`. A finished batch's name is refused (`_refuse_a_finished_name`, 4691).
- **Unnamed columns**: `converting.py` names a calculation with no alias `_c{n}` (749, 859),
  as Hive does; that name goes into the Table reference, the notebook and the compare.
  `comparisons.py:269` already says a calculation with no name needs one. With six Staging
  tables and no aliases, the user's final write was refused by `guard_write_lines_up`
  (`refusals.py:380`): Hive fills columns by position, and the SELECT didn't line up with the
  Table reference.
- **Copilot files**: sources in `tools/copilot_sources/`; shared blocks `_always.txt`,
  `_lean.txt` and `_off_the_workflow.txt` (8.11's A12), placed by `tools/copilot_files.py`.
  No file has a "name every column" rule; files 10, 11, 12, 15, 20, 23 and 24 write Hive, and
  19 writes a Metric request whose Hive the user's chatbot writes.
- **Evaluations** (`docs/copilot-eval.md`): every task is one turn; the Metric request
  evaluation (`tools/metric_eval.py`) already carries a proxy turn by turn.

### The version

8.12, raised in the last ticket on the user's word: "we can just go to 8.12 on main when the
time comes" (Q2, Q26).

## Settled (grilling, 2026-12-18 and 19)

- **Q2** No 8.11 export; main goes from 8.10 to 8.12.
- **Q3** The failing reply can't be shared: "a statement with six staging tables and apparently
  no aliases and the final select couldn't figure out the dependencies and refused the build
  because it couldn't guarantee column positions." Rebuilt from the Example database.
- **Q4** Steering only, each rule traced to a real failure; dev, held-out and baseline tasks.
  The user: "I want the code to be built with composer utility in mind unless explicitly told
  otherwise. Perhaps we can include a trigger phrase. why would I ever want to build a sql
  statement that can't be converted?"
- **Q5** The behaviors that cost the user time: 1 (Hive convert can't take), 4 (rewriting
  code not asked about), 6 (long explanations), 7 (fixing one thing, breaking another).
- **Q11** A conflict is any file convert would write that exists with other contents, whoever
  wrote it. Each is answered `"overwrite"` (proposed, with a warning naming the file and that
  the old one goes to `admin/removed/`) or `"keep"`, or every file at once with `all_files`.
  This replaces `fresh/`.
- **Q12** A finished batch's name can be used again, through the same answers; overwriting
  archives the finished folder. A source table's Table reference is never overwritten.
- **Q13** Each `_cN` column is a Decision of its table, with a name proposed from its
  expression (`sum_duration`); the answer renames it everywhere convert writes it.
- **Q14** The term: **Convertible Hive** (`CONTEXT.md`).
- **Q15** Its rules: every output column aliased, in each Staging table and the final SELECT;
  the final SELECT names the target's columns in its order; no `SELECT *` from a Staging table;
  each Staging table written once, before it's read. Checked by running `project.convert` on
  Copilot's Hive, not by a pattern: a reply fails on any `_cN` or any refused write.
- **Q16** "plain Hive" in a request turns the rules off; file 00 says so in one line.
- **Q17** In files 10, 11, 12, 15, 19, 20, 23 and 24; file 19's Metric request asks the
  user's chatbot for Convertible Hive, with the same rules.
- **Q18** Change only what's asked: the cells changed come back, every other line exactly as
  the user had it. A task gives the user's code and a one-line change; any line changed
  outside what the change needs fails.
- **Q19** Code first, then at most three sentences, only what the user must do or decide. A
  reply with more fails, A12's step list not counted.
- **Q20** Two-turn tasks: turn 2 gives a real Toolbox refusal of turn 1's reply, or a one-line
  correction; the second reply must fix it and keep all the first got right.
- **Q22** The user: "stop immediately on any overwrite to allow the user to make a decision. I
  want to keep the decisions and issues with scripts batched." Any conflict: convert writes
  nothing and lists every conflict in the batch at once.
- **Q23** `overwrite=True` means `{"all_files": "overwrite"}` for one version, with a warning
  naming the new way; 8.13 drops it. The Upgrade archives any `fresh/` folder.
- **Q24** The compare pairs each renamed column with the original's `_cN` by the convert
  record and names both.
- **Q26** The raise to 8.12 is the last ticket, as 8.11's ticket 10.
- **Q27** The stop ends with a ready-to-paste `OVERWRITE = {...}` for the names cell, one line
  a file, each `"overwrite"` with its warning in a comment; step 1 passes it,
  `project.convert(..., overwrite=OVERWRITE)`. Run again, convert archives and writes as
  answered, and stops again only on a conflict `OVERWRITE` doesn't answer. `check()` names a
  batch waiting on its answers.

## Tickets

Written 2026-12-19.

- [01 Convert stops before it overwrites](issues/01-convert-stops-before-it-overwrites.md)
- [02 A column with no name is a Decision](issues/02-a-column-with-no-name-is-a-decision.md)
- [03 The behavior tasks, and today's baseline](issues/03-the-behavior-tasks.md)
- [04 Copilot writes Convertible Hive](issues/04-copilot-writes-convertible-hive.md)
- [05 Copilot changes only what's asked, briefly, and keeps what worked](issues/05-only-what-is-asked.md)
- [06 The docs](issues/06-the-docs.md)
- [07 8.12: the Upgrade step and the raise](issues/07-eight-point-twelve.md)
- [08 A Run value's date, recorded by an earlier write, stops a later one](issues/08-a-date-run-value-stops-a-later-write.md)
  (added 2026-12-19 from a user's report on 8.10; the 8.12 export waits on it)

01 and 03 block nothing of each other; 02 waits on 01 (both write the convert notebook and
`project.py`'s convert); 04 and 05 wait on 03 (they need its baseline); 05 waits on 04 (both
change file 00); 06 on 01, 02, 04 and 05; 07 on all; 08 on 07 (both write `to_8_12`).

### Who owns which file

| File | Ticket |
|---|---|
| `sqlglot_composer/project.py` (convert, `_BatchFiles`, `check()`), `workflows.py` (the convert notebook) | 01, then 02 |
| `sqlglot_composer/converting.py`, `decisions.py`, `comparisons.py` | 02 |
| `tools/copilot_eval.py`, `tools/copilot_eval_tasks.py`, `tools/excel_eval*.py`, `tools/metric_eval*.py`, `docs/copilot-eval.md` | 03 |
| `tools/copilot_sources/` (but 00), `tools/copilot_files.py`, `copilot/` | 04 |
| `tools/copilot_sources/00_start_here.txt`, `_always.txt` | 04, then 05 |
| `docs/` how-tos, `README`, `CHANGES.md`, `CONTEXT.md`, `worked_examples/` | 06 |
| `sqlglot_composer/version.txt`, `upgrades.py`, `tests/upgrade_from/8.11/` | 07 |
| `sqlglot_composer/unchecked.py` (`record_run_values`), `running.py`; `upgrades.py`'s `to_8_12` again | 08 |

## Decisions so far

(each ticket's pointer, as it resolves)

- 01: convert stops before it overwrites, answered in `OVERWRITE` (f8aad68f).
- 03: the behavior tasks T73 to T88 and the haiku baseline (55bd687f).
- 04: Convertible Hive in Copilot files 10, 11, 12, 15, 20, 23, 24, and in short as file 13's
  R15; Hive for the convert Workflow routes to 13 (cf4b48ac, 0a501af3). Its Excel and Metric
  rounds run after 05.
- 02: a `_cN` column is a "columns" Decision, proposed in COLUMN_NAMES (1fa6e6c9).

## Out of scope

- Behaviors 2, 3, 5 and 8 of Q5's list: the user named only 1, 4, 6 and 7.
- Overwriting a source table's Table reference (Q12).
- Keeping state about which files belong to a Project name: the user wants explicit
  overwrites in its place.
- A usability round: only when the user asks for one.
