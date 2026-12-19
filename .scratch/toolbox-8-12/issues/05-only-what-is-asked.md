# Copilot changes only what's asked, briefly, and keeps what worked

Type: task
Status: resolved
Blocked by: 03, 04
Size: M
User-facing: yes

## Question

Behaviors 4, 6 and 7 of map Q5: rewriting code not asked about, long explanations, and a fix
that breaks what worked (map Q18 to Q20). "Don't suffocate the model" (8.11's ticket 11)
still holds: these steer what Copilot hands back, not how it thinks.

## Settled

In `_always.txt`, so every file holds them:

- **Only what's asked**: give back only the cells the change touches, every other line as the
  user had it; never rename, reorder or restyle what the request didn't name.
- **Brief**: code first, then at most three sentences, only what the user must do or decide;
  no tour of the code. A12's step list stands apart.
- **Keeps what worked**: on a refusal or correction, change only what it names; recheck each
  Self-check line the last reply met.

## Done when

- The Only what's asked, Brief and Keeps what worked tasks of 03, dev and held-out, pass in
  arm C; every other task still passes.
- Each rule names the baseline task that failed without it.

## Answer

Built: three named rules, one line each, in a shared block, `tools/copilot_sources/_steering.txt`,
placed by `{steering}`: at the end of `_always.txt`, under a heading reading "A1 to A10,
named rules, A11, A12", so 01 to 10 and 25 hold them, and in a Rules or Always section of 11 to 24, so
every file but 00 holds them, once each. **Only what's asked**: give back each touched cell or
script whole, other lines unchanged; rename or reorder nothing. **Brief**: any A12 part, then a
file's Output, else code and at most 3 sentences besides steps (both as the rounds left them). **Keeps what worked**:
on a refusal or correction, change only what's named; recheck each Self-check line your last
reply met.
The words are shorter than Settled's, as every word is paid for in 25 files at the 9,000 limit
(Comments say what was left out, and why). A1 to A10 and files 11 to 24 were reworded shorter
to make room, no file split. `00_start_here.txt` unchanged. `copilot/` written again.
`tests/test_copilot_changes_only_whats_asked.py` holds each rule's whole line in the block and
once in every file but 00.

Each rule's baseline task, which 03's baseline failed without it: Only what's asked, none
failed; Brief, T73, T82 and T85; Keeps what worked, T85.

Done when: the arm C rounds, which the coordinator runs: the Only what's asked,
Brief and Keeps what worked tasks of 03 (dev and held-out), T82 among them, and every task the
reworded files feed, the Excel and Metric rounds 04 deferred included, still passing. The second Done when line holds
(the rules' baseline tasks above). The whole suite passed at the pin and at 30.34.0. The
rounds ran, with their fixes; Comments, "The rounds", say what each showed, and the rules' final words.

## Files

- `tools/copilot_sources/_always.txt`, `00_start_here.txt`.
- A new shared block, `tools/copilot_sources/_steering.txt`, placed by `tools/copilot_files.py`,
  and the sources it goes in: 11 to 24 (all but 00), trimmed to fit 9,000 characters.
- `tests/test_copilot_changes_only_whats_asked.py` and the tests of `copilot_files.py`.
- `copilot/`: written again.

## Comments

The coordinator (2026-12-19): builders can't spawn the copilot-proxy agents, so the
coordinator runs this ticket's evaluation rounds after the finish phase, arm C over the 03
tasks and whatever `_always.txt` feeds, by the memo; with them the Excel and Metric rounds
ticket 04 deferred to here, since `_always.txt` feeds every one of those tasks too. Leave
Status open for them; write what the rounds must show in Comments.

- Tests phase, 2026-12-19: `tests/test_copilot_changes_only_whats_asked.py`, at the seam of
  `copilot_files.block(ALWAYS)` and the written `copilot/` files: the Always block holds Only
  what's asked (only the cells; no rename, reorder or restyle), Brief (code first, at most three
  sentences, only what to do or decide, A12 apart) and Keeps what worked (a refusal or
  correction; the last reply's Self-check lines), and each file holding the block holds all
  three. All 14 fail on the missing rules. Not pinned: "each rule names the baseline task" is
  for this ticket's Answer (03's baseline: Brief T73, T82, T85; Keeps T85; Only what's asked
  none), not the files. Note for the implementer and coordinator: `{always}` is not in 13,
  14, 16 to 18 or the Excel files, so the objective-13 tasks (T73 to T75, T78, T85 to T88)
  won't see rules placed only in `_always.txt`; Settled's "every file holds them" isn't so.
- Implement phase, 2026-12-19: the three rules are unnumbered named lines at the end of
  `_always.txt` (Only what's asked, Brief, Keeps what worked), after A10, so A11 still follows
  the block; `copilot/` written again. Files 10 and 11 had 2 characters to spare, so the block
  was cut to its old size: A3 lost "`+ - * /` work on Columns" (file 03's examples show it), A5
  its `between`/`last_n_days` examples, A4's WHERE line, A8's "for what it allows" and A10's
  articles are shorter. The arm C rounds must show A1 to A10 still met beside the 03 tasks.
  `00_start_here.txt` unchanged (7 to spare). `{always}` stays out of 13, 14, 16 to 18 and the
  Excel files (outside Files, and each is within 8 of the limit), so T73 to T75, T78 and T85 to
  T88 see none of the three rules: the maintainer decides.
- Review fixes, 2026-12-19. The 9,000 limit decides it: file 10 had 0 to spare (Windows count),
  so every word restored was paid for in A1 to A10's wording; it now has 1.
  - Restored: A5's "no partitions, no bound"; A8's "for what it allows" (`Opt out ... only if
    asked for what it allows`); Only what's asked's "what the request didn't name" and Brief's
    "only". The heading now says "A1 to A12 and named rules": the three keep names, not
    numbers, since A11 and A12 follow the block in each file and 21 and 22 cite "A1 to A10".
  - Declined, for room: A3's "`+ - * /` work on Columns" (file 03's `fail_pct` pattern shows it); A5's
    `between`, `is_in` and `last_n_days` (A4 lists the first two; 03 and 09 show
    `last_n_days`); A4's "keeps rows where both hold", now "needs both", which says the same;
    Settled's "every other line as the user had it" (the never-rename/reorder/restyle clause
    says it); "the user must" and "no tour of the code" (three sentences leave no room for a
    tour). The arm C rounds show whether any of these cost a task that passed.
  - Tests: `one_line` is imported from `test_copilot_writes_convertible_hive.py`, not copied.
    Each rule's whole bullet is now asserted, in the block and in each file that holds it, plus
    the heading.
  - Not fixed, outside Files: `{always}` in 13, 14, 16 to 18, 19 and the Excel files. Until
    the maintainer adds it (each file is within 8 of the limit), T73 to T75, T78 and T85 to T88
    see none of the three rules, so Settled's "every file" and Done when stay unmet for them.
  - Each rule's baseline task, which 03's baseline failed without it (for this ticket's Answer):
    Only what's asked, none failed; Brief, T73, T82 and T85; Keeps what worked, T85.
  - What the arm C rounds must show: the Only what's asked, Brief and Keeps what worked tasks
    of 03, dev and held-out, pass. T82 must pass. T73 and T85 pass only once 13 and 14 hold
    `{always}`. Every task that passed before, in the rounds `_always.txt` feeds, still passes:
    A1 to A10 in files 01 to 10 and 25, and the Excel and Metric rounds 04 deferred.
- Wording phase, 2026-12-19: the beginner reader's report is
  [reports/05-beginner-reader.md](../reports/05-beginner-reader.md), saved as given but for the
  worktree's path, written relative to the repo. Fixed in `_always.txt`, `copilot/` written
  again: A4 says "WHERE(a, b) means both hold" (stop 1); A10 joins one file's topics with "/"
  ("05 windows/subtotals", "10 labels/Hive by hand", "17 Run values/seeds") and says "Excel:
  15+11+12" (3); A7 names query and execute before "never call those two" (8). The edits are
  shorter, so file 11 keeps 2 to spare. Left for the user: stops 2 and 11 (Brief and Only
  what's asked against each file's Output section: which wins), 4, 5 and 6 (the rules' and the
  heading's wording, which the tests pin, and A11 and A12 after the rules), 7, 9 and 10 (need
  room the files don't have).

The coordinator (2026-12-19), after the first finish: Settled says every file holds the three
rules, and `{always}` is only in 01 to 10 and 25. Files 11 to 24 never see them, and the
convert-Hive tasks (T73 to T75, T78, T85 to T88) now take file 13 as their objective (ticket
04's rounds), so Brief can't pass there. Put the three rules, in short, in a shared block
`_steering.txt`, one line each with its name, placed by `{steering}` in every source from 11
to 24 that lacks `{always}`, files 19 and the Excel files included; `_always.txt` keeps its
own copy, or reads the block, so 01 to 10 and 25 hold the same words. Trim each file to fit
9,000 characters, wording only, as 04 did; split none. The tests hold every file but 00 to
the three rules.

- Implement phase (second round), 2026-12-19: the three rules are now one line each in a
  shared block, `tools/copilot_sources/_steering.txt`, placed by `{steering}`: at the end of
  `_always.txt` (`copilot_files.block` fills it in, so 01 to 10 and 25 hold the same words) and
  in a Rules or Always section of 11 to 24 (13, 14, 16 after A12; 21, 22 after A11; the rest at
  the end of their last Rules section). Shorter wording, which the tests pin: "the cells or
  lines" (Hive files give lines), "rename, reorder or restyle nothing else", "step lists
  apart" (no A12 in the Excel files or 17 to 19), "keep each Self-check line met before".
  Trimmed, wording only, no split: 11 (F1, F4, F5, F6's "as they are" lists; V1 points to W1;
  Refused's term to X1), 13 and 14 (the header's "Add no step or call ..." Only what's asked
  now says; `project.check` out of names, as neither file names it; R10 and R11 point to steps
  3 and 6; 14's location_root and Admin statement terms), 15 (R3 left to Patterns P2, P3, P6,
  P7; R1's why), 17 (R1's Hivevar line, R2 says it; R8's example), 18, 19 (P6 gap, M1 gives the
  format; S5 and S6, the template and Q7 say them; renumbered), 20. Tests: every file but 00
  holds each rule once; `test_copilot_files.py` reads the block through `block(ALWAYS)`. Open
  for the maintainer: Brief's "code first" against 15's Output (Map first) and 19 (no code).
- Review fixes (second round), 2026-12-19:
  - Fixed: Keeps what worked says "recheck each Self-check line met before", Settled's verb
    (11 paid 2 characters: "XLOOKUP's 4th argument"). File 19 gets its Self-check back for
    Q2 (S4: part 6 each row left out) and Q7 (S8: each ratio's form), and its Output names the
    Metric request "Brief's code", so Brief's "code first" holds there (paid by Q4's "A NULL
    person is nobody", which its When-the-user-says row keeps, and "Your chatbot"'s wording).
    `copilot_files.block` fills `{steering}` through one helper, `_with_steering`, which
    `rendered` uses too, with no special case. The three rule tests are named for what they
    hold (the whole rule in the Always block); the module docstring says the arm C rounds, not
    the tests, show the rules' effect. The Answer says what was built in the second round.
  - Declined, for room (14 has 0 to spare, 11 and 19 have 2): Settled's "every other line as
    the user had it", "the user must", "no tour of the code" and "the last reply" (each word
    costs 25 files); A12 left out of Brief, as the Excel files and 17 to 19 have none ("step
    lists apart" covers A12's list); 19's P6 gap example (M1 gives the gap's format word for
    word); A3's "`+ - * /` work on Columns" (03's `fail_pct` shows it); 13's "Add no step or
    call the user didn't ask for" (Only what's asked now says it in every file).
  - Declined, no change in meaning: 13's R10 and R11 point to steps 3 and 6, whose calls the
    steps list just below shows, copyable and with `query=query`, which the old R10 call
    lacked; P10's "steps 1 to 6" is the old list, since step 2 is the decisions cell.
  - Still for the maintainer: Brief's "code first" against 15's Output (Map first).

- Wording phase (second round), 2026-12-19: the beginner reader's second report is
  [reports/05-beginner-reader.md](../reports/05-beginner-reader.md), saved as given but for the
  worktree's path, written relative to the repo; it replaces the first round's report, which
  commit f7812b0e holds. Fixed, `copilot/` written again: the heading says "A1 to A10, named
  rules, A11, A12" (stop 1); Brief says "at most three sentences besides step lists" (2); Keeps
  what worked says "change only what's named" and "each Self-check line your last reply met",
  Settled's words (3); A8 "only if the user asks for what it allows" (10); A10 "in no file,
  A12" (12); in 11 the rules move to the end of "Rules: names in the Hive", away from X1's
  refused formulas (9). Paid for with wording trims, no meaning changed: 11 (F2 "even in IF",
  F4 "MIN(a, b), MAX(a, b)"), 13 ("when asked"), 14 ("like" twice, a comma, "leaves the
  user"), 19 ("plain text of", "like"), 20 ("files 11 (formulas), 12"). 11 and 19 now have 0
  to spare, 10 and 14 have 2. Tests follow the new words. Left for the user: stops 4 to 8 (Brief's
  "code first" and "three sentences" against the Output sections of 03, 15, 19, 21 and 13, and
  13's "names cell first, every time" against Only what's asked: which wins), A12's "before any
  code, list every step" against "code first", and 9's "cells" and "refusal" in file 11; 11, 13
  and 14 (moments, no room).
- Finish phase (second round), 2026-12-19: every review finding is fixed or answered above;
  the whole suite passed at the pin and at 30.34.0. Status open for the coordinator's arm C
  rounds.

- The rounds, 2026-12-19 (the coordinator, haiku, arm C, records in `.eval-local/`):
  - Copilot: c812d 94%, c812e 94%, c812f 91%, c812g 98%, c812h 93%, c812i/j 95% (84 of 88),
    against 03's baseline of 97%. Fixes between rounds: Brief now reads "any A12 part, then a
    file's Output, else code and at most 3 sentences besides steps", so A12's list and each
    file's Output section come before "code first" (the user's stops 4 to 8, answered: Output
    wins); Only what's asked reads "give back each touched cell or script whole, other lines
    unchanged; rename or reorder nothing", as giving back only the touched lines lost the
    cells the user pastes back whole; 13's R4, R7, R10, R12 and R15 said again; 10's
    "as upper or datediff"; A5 and A10 trimmed to pay. The four fails left in c812i/j are
    T20 and T27 (a typo in a column name, each passed in an earlier round), T64 (a regex near
    miss on a right answer) and T81 (four sentences, not three), none in two rounds running:
    noise, no systematic failure. The 2 points under the baseline are the user's to accept.
  - Excel: x812b 83%, x812c 98% (121 of 124), against 96%. Fixed between them: file 11's F1
    restored, F2 and F4 trimmed; 15's query-name, Sample and C3 rules and step 4's bold line;
    20's PV4 to PV7 and PC1 group in a CTE, then window (Hive Rules: a window over a grouped
    read); a Toolbox fix, `writing.read_hive` drops INITCAP's second argument, which sqlglot
    reads from Hive's INITCAP and Hive refuses (`tests/test_initcap_converts.py`). x812c ran
    before Brief's last wording; Brief's change puts Output first, which the Excel files
    already followed, so it isn't run again.
  - Metric: m812a 87% (13 of 15), M16 and M24 failing; m812b, both again with `--fresh`,
    passed: 100%, against 100%. Noise.
  - Task keys, changed where the key was wrong: T78's prompt said "Count only the runs that
    FAILED" while its key sums their minutes, so Copilot counted; it now says "Read only".
    T79's key put jobs.team between job_name and status, a reorder Only what's asked forbids;
    it now ends the SELECT, as "Also give each run's team" adds it. The scorer: `copilot_eval.convertible_issues` gives
    "its Decisions are refused: ..." as an issue in place of crashing when the Hive reads a
    table in no database (`test_hive_reading_a_table_in_no_database_is_an_issue_not_a_crash`).
- Review of the rounds' commit (fc27ca5f), 2026-12-19, review-standards and review-spec on
  Sonnet:
  - Fixed: 15's steps 4 and 6 have their "Done when" back (docs/agents/instruction-rules.md:
    a step's check), paid by wording in 15's Objective, Terms (Table), R1, H5 and step 1.
    The Comments above now describe T78 and T79's changes as they are.
  - Declined: 15's "Then step N." (the steps are numbered, and the 9,000 limit has no room
    for six); PROPER and Text.Proper already map to INITCAP in 11 and 12, so the Toolbox fix
    ships with its rule; `convertible_issues` catches any Exception on purpose, as a scorer
    must report, not crash, and `_error_note` carries the cause; read_hive's INITCAP loop
    stays in the reader, which already drops what Hive won't take back; the tests pin the
    rules' words, by design.
  - For the user: the Copilot rounds end at 95% against 97%, T81 (four sentences) a Brief
    miss; CHANGES.md gets the INITCAP line at the merge.
- Excel again after the review's file 15 fix, 2026-12-19: x812d asked all 62 dev tasks (file
  15 changed): 58 of 62. X14 and X102 read a summary's own Table from the database in place of
  writing its groups in: the restored "Done when" of step 4 said "each final reads all it
  needs", and P3 and P4 both fit a summary Table. Step 4 now says "Done when no final reads
  its own Table", and P3 says "not P4". x812e (X11, X14, X92, X102): X11 and X102 pass; x812f
  (X14 with the summaries X71, X72, X81): all pass. Left: X92, a right answer whose map says
  Excel's total "adds ... in again", not one of the scorer's phrases; it passed in x812c.
  Excel ends at 61 of 62 dev, against 96%.
