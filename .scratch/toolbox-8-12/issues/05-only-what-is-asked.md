# Copilot changes only what's asked, briefly, and keeps what worked

Type: task
Status: open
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

Built: three named rules at the end of `tools/copilot_sources/_always.txt`, after A10, under a
heading now reading "A1 to A12 and named rules", so every file holding `{always}` (01 to 10 and
25) holds them: **Only what's asked** (only the cells the change touches; never rename, reorder
or restyle what the request didn't name), **Brief** (code first, then at most three sentences,
only what to do or decide; A12's step list apart) and **Keeps what worked** (on a refusal or
correction, change only what it names; recheck each Self-check line the last reply met). A1 to
A10 were reworded shorter to pay for them within 9,000 characters (Comments list each cut), and
A4, A7 and A10 reworded after the beginner reader. `00_start_here.txt` unchanged. `copilot/`
written again. `tests/test_copilot_changes_only_whats_asked.py` holds each rule's whole bullet
in the block and in each file that holds it. The whole suite passed at the pin and at 30.34.0.

Each rule's baseline task, which 03's baseline failed without it: Only what's asked, none
failed; Brief, T73, T82 and T85; Keeps what worked, T85.

Done when, still waiting:

- The arm C rounds: waits on the coordinator, who runs the Only what's asked, Brief and Keeps
  what worked tasks of 03 (dev and held-out), the tasks `_always.txt` feeds, and the Excel and
  Metric rounds 04 deferred. T82 must pass.
- T73 to T75, T78 and T85 to T88: wait on the maintainer adding `{always}` (or the three rules)
  to files 13, 14, 16 to 19 and the Excel files, outside this ticket's Files and each within 8
  of the limit; until then those tasks see none of the three rules.

## Files

- `tools/copilot_sources/_always.txt`, `00_start_here.txt`.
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
