# Copilot writes Convertible Hive

Type: task
Status: resolved
Blocked by: 03
Size: M
User-facing: yes

## Question

Make Copilot write Convertible Hive unless the user says "plain Hive" (map Q14 to Q17).

## Settled

- A shared block, `tools/copilot_sources/_convertible.txt`, placed by `tools/copilot_files.py`
  in files 10, 11, 12, 15, 20, 23 and 24 as `_off_the_workflow.txt` is placed: the four rules
  of Q15, each with the refusal or guess it prevents, and the Self-check line "Every column has
  a name; the final SELECT is the target's columns in order."
- File 19: the Metric request it writes asks the user's chatbot for Convertible Hive, the same
  four rules in the request's words.
- File 00: one line, "Hive is Convertible Hive unless the user says "plain Hive"", and the term
  in its Terms.
- Each file stays within 9,000 characters; one over is trimmed or split, as the memory
  `copilot-files-may-be-added` allows.

## Done when

- The Convertible tasks of 03, dev and held-out, pass in arm C and arm R; every other Copilot,
  Excel and Metric task still passes (re-run only what the changed files feed, by the memo).
- Each rule names what it traces to, in the ticket's Answer. The haiku baseline (ticket 03)
  failed no Convertible task; the coordinator decided (2026-12-19) the rules stand all the same,
  traced to the user's own failure with Microsoft Copilot (map Q3: six Staging tables with no
  aliases, a write refused), which haiku doesn't reproduce. The Convertible tasks must still
  pass, and the change must break no other task.

## Answer

The four rules of `tools/copilot_sources/_convertible.txt` all trace to the user's own failure
with Microsoft Copilot (map Q3: six Staging tables with no aliases, and a write refused). Each
rule also names the guess or refusal it prevents:

- Alias each column, in each Staging table and the final SELECT: map Q3's unaliased Staging
  tables. Convert names such a column `_c0` and on, as Hive does.
- The final SELECT is the target's columns in order: map Q3's refused write. A write whose
  columns aren't the target's, in order, is refused.
- No `SELECT *` from a Staging table: a star hides the columns convert must name, so it guesses
  them (Q3's Staging tables).
- Each Staging table written once, before it's read: a read of a Staging table not yet written
  is refused (Q3's six Staging tables, read in turn).

The haiku baseline (ticket 03) failed no Convertible task. The rules stand anyway, as the
coordinator decided on 2026-12-19.

What it built: the shared block `tools/copilot_sources/_convertible.txt` (a `## Convertible
Hive` section: the plain-Hive switch, the four rules above, and the Self-check line "Every
column has a name; the final SELECT is the target's columns in order."), which
`tools/copilot_files.py` places by `{convertible}` before `## Self-check` in files 10, 11, 12,
15, 20, 23 and 24, every shared block now read by `copilot_files.block(path)`. File 19's
request carries a Hive line under its title asking the chatbot for Convertible Hive in its own
words; file 00 gains R10 ("Hive is Convertible Hive unless the user says "plain Hive"") and the
Term. Every file stays within 9,000 characters by wording trims listed in Comments; none was
split. The six quotes of convert's step 1 in `tools/copilot_eval_tasks.py` and file 17 carry
`OVERWRITE = {}` and `overwrite=OVERWRITE`. `copilot/` is written again, and
`tests/test_copilot_writes_convertible_hive.py` holds all of it. The whole suite passed at the
pin and at 30.34.0; the 30.34.0 snapshot was written again by that run.

The coordinator's rounds (2026-12-19, haiku, records in `.eval-local/`):

- Arm C, every task (`2026-12-19-c812a`, `c812b`): 86 of 88. The Convertible tasks all pass;
  T81 and T82 fail only Brief, which is ticket 05's.
- Arm R (`r812a`, `r812b`, `r812c`): the first round routed T73, T74, T75, T78 and T85, Hive
  asked for the convert Workflow, to file 13, never 10, so they failed. Haiku read "Hive I'll
  convert" as the convert Workflow's, and so did the user's own Copilot (map Q3, file 13
  loaded). So the coordinator made file 13 their objective: the five tasks moved from 10 to
  13; file 13 gained P18 and R15, the four Convertible rules in short (the shared block
  doesn't fit it); file 00's R10 sends Hive for the convert Workflow, even refused there, to
  13. Then 83 of 88: every Convertible task routes right. T48, T64, T67, T76 and T83 failed;
  T64 and T67 failed in earlier rounds too, and T48 and T83 passed in this effort's first two
  rounds, so routing for them wavers from round to round.
- Excel and Metric: the changed files feed every Excel and Metric task (124 and 28, an
  estimated 2.5M tokens). Ticket 05 changes `_always.txt`, which feeds them all again, so the
  coordinator runs them once, after 05, and holds both tickets to them there.

## Files

- `tools/copilot_sources/_convertible.txt`: new.
- `tools/copilot_files.py`: its placing.
- `tools/copilot_sources/` 00, 10, 11, 12, 15, 19, 20, 23, 24.
- `copilot/`: written again.
- `tools/copilot_eval_tasks.py`: only the five tasks quoting convert's old step 1 call
  (8.12 ticket 01's hand-over); and Copilot file 17's quote of it.

## Comments

- Coordinator, 2026-12-19: builders cannot spawn the copilot-proxy agents, so the phased
  build writes the rules and the files and checks them by the suite; the coordinator runs the
  evaluation rounds (Convertible tasks, arms C and R, and the tasks the changed files feed) after
  the finish, and records them here.
- Tests phase, 2026-12-19: `tests/test_copilot_writes_convertible_hive.py`, at the seam of
  `copilot_files` (`CONVERTIBLE`, `rendered("{convertible}")`), the written `copilot/` files
  (the block in 10, 11, 12, 15, 20, 23 and 24 only, with Q15's four rules and the Self-check
  line; file 19's request in its own words; file 00's "plain Hive" line and Term), and
  `copilot_eval_tasks.TASKS` and sources 13 and 17 quoting step 1 with `overwrite=OVERWRITE`
  and `OVERWRITE = {}`. All fail on the missing behaviour; 13's quote already passes.
- Implement phase, 2026-12-19: `_convertible.txt` is a `## Convertible Hive` section (the
  plain-Hive switch, Q15's four rules each with the `_c0` guess or refusal it prevents, and the
  Self-check line), placed by `{convertible}` just before `## Self-check` in 10, 11, 12, 15, 20,
  23 and 24, with no rule IDs so no workbook test ties it; file 19's template ends with a
  "Hive: Convertible Hive." line, file 00 gains R10 and the Term; the six step 1 quotes in
  `copilot_eval_tasks.py` and file 17's carry `OVERWRITE = {}` and `overwrite=OVERWRITE`. To stay
  within 9,000, 00, 10, 11, 15, 17 and 19 were trimmed of lines another line already says
  (self-check lines repeating a rule, 15's R3 and R1, 11's Formula column Term, 10's R7 and R8,
  file 19's "do" lines that repeat a rule); no file was split. `copilot/` written again by
  `tools/copilot_files.py` and `tools/merge_copilot_files.py`. The test file's docstring was
  reflowed for ruff's E501.
- Review fixes, 2026-12-19: the implement phase's trims are undone. Sources 00, 10, 11, 15, 17
  and 19 were taken back to their text before this ticket, and only the ticket's lines added
  again. Rendered, those six files came to 9,197, 9,435, 9,502, 9,509, 9,032 and 9,106 (the
  Windows count), so each still needed a trim. Each trim is listed here; no rule, Index row,
  Pattern, step goal or transition is dropped:
  - 00: step 1 keeps "Done when"; R10 and the Term are added. The trims are wording only, in
    the "Which file" list (the Index routes): 11's xlsx clause, 15's and 18's tails, 21's
    "a month, the wide shape". Also the intro's "and FROM", "in order", the Copilot file and
    Workflow Terms' wording, and `status string` in step 3's example.
  - 10: C1 to C4 are kept, C1 taking C2's dict-keys check (C3 and C4 renumber to C2 and C3).
    Steps 1 and 2 keep their goals and transitions. P5's example stays in R6, verbatim. R7
    routes the Script tag's answers to 07 and 17 (17's R10 holds `hive_date`). R8 keeps
    "where a file 25 admin function does it, name file 25", with `set_properties` as its
    example. The bold line now points to the Steps, which it repeated. The Objective, the
    Load line, W1's dict and the W1, W2 and Output wording are shortened.
  - 11: C2, C4 and C5 are kept: typed-over CASE and text date in one line, then the AND(, OR(
    and NOT( check. The Formula column Term is dropped because file 15, always loaded with
    11, defines it. F8's summary sentence (file 15's R1), W1's map (file 15's Output) and F9's
    "Hive reads t again" reason are dropped. So is F2's IF(AND()) example: "even inside IF"
    replaces it. M1's reason is shortened, and the intro and Load lines are tightened.
  - 15: C6 (Total Row) and C10 (CTE read once) are kept. Every step keeps "Done when". C3
    drops "the final's columns are its Table's, in order", which the Convertible Self-check
    line says. R1 says "-IFS" for the five names. R3 is merged without the earlier draft's
    clash with P1: it now says "a Table with a formula column, or loaded by a query". H1
    drops its 4.1 aside and H2 its reason. The Sample Term drops "read the table", which
    step 4 and C4 hold. The bold line, the Load line, the Table Term and Output's map line
    are shortened.
  - 17: C2 ("all_tables") is kept. The bold line's "add no cell they didn't ask for" points
    to R7 and R11, which say it. Also W1's docstring, the Partition Term and R4's flow.
  - 19: the "noisy", "serious" -> D3 line is dropped, as D3 names both words. "two columns:
    X and Y" moves into C2, and "how fast someone reacted" moves into M1. The Hive line now
    sits under the request's title, so no chatbot takes it for a tenth part. S2 checks it
    there, and "Staging table" is capitalised. The Objective is shortened.
- Review fixes: `copilot_files.block(path)` now reads every shared block. `rendered` and the
  test's `convertible()` use it. The `>= 5` bound is explained: ticket 01's hand-over named
  five tasks. `_convertible.txt` is worded more briefly, with the same four rules and the
  same Self-check line.
- Declined: making the self-checks mirror every rule. Instruction-rules asks for "a short
  list", and the C lines above are kept anyway. Also declined: changing the code path for
  ADR 0016. `workbook_formulas.py` aliases each column with its header (`exp.alias_`), and
  `tests/test_convert_workbooks.py` runs its Hive through convert, so the two paths already
  agree. The one place outside Files: `tests/test_copilot_files.py` still reads ALWAYS, LEAN
  and OFF_THE_WORKFLOW with `read_text().strip()`, not `copilot_files.block`.
- Not shown here: the evaluation rounds. They stay with the coordinator, as the first
  comment says.
- `copilot/` written again by `tools/copilot_files.py` and `tools/merge_copilot_files.py`.
- Wording phase, 2026-12-19: the beginner reader's report is
  [reports/04-beginner-reader.md](../reports/04-beginner-reader.md), saved as given but for the
  worktree's path, written relative to the repo. Fixed: the block reads "write Hive that
  convert takes" and "or convert guesses its columns" (stops 4, 5); file 00's Term has no
  second colon and says "its table's columns" for "the target's" (8); file 19's Hive line is
  in the chatbot's words, "intermediate table" and "the target table's columns in order", and
  the request is "its title, the Hive line, a section per column" (9, 10); file 11's M3 is
  wrapped again (11). To stay within 9,000: 10's R8 says "does it" and is wrapped one line
  shorter, 11's Objective says "giving", 00's intro says "like SELECT". Left for the user:
  stops 1, 2, 3, 6, 7, 12, 13 and 14, which change what a line claims, the Settled wording, or
  need room 10 doesn't have.
- Finish phase, 2026-12-19: `tests/snapshot/known-30.34.0.txt` written again by the whole-suite
  run at 30.34.0 with `SNAPSHOT_WRITE=1`, every test passing. Status stays open until the
  coordinator's evaluation rounds pass (Done when 1). No `CHANGES.md` line: it has no 8.12
  section yet.
- The coordinator, 2026-12-19: 04's rounds ran with 05's, as the files they load are the same
  (05's Comments, "The rounds"): Copilot 95% of 88 against 97% (T20, T27, T64, T81, none failing
  twice), Excel 61 of 62 dev, Metric 15 of 15. Every convertible check passed: no task's Hive
  was refused by convert. Resolved with 05's merge.
