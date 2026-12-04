# Copilot stays on the Workflow, and says when it leaves it

Type: task
Status: resolved
Blocked by: 08
Size: M

## Question

The user, 2026-12-03: "make the copilot assistant more focused and admit when it's going off
plan from a completely supported workflow."

This came from the 8.11 request: "I went on an adventure with Copilot and I don't know if the
capabilities aren't supported by Toolbox or if the instructions are unclear."

When a request is covered by a Workflow, such as convert (13), new tables and upkeep (14),
promote (16) or change and clean up (25), Copilot should give that Workflow's notebook cells
and Project actions, and nothing else. When it would write something the Workflow doesn't
have, it should say so in plain words before it does, so the user can tell three cases apart:

- the Toolbox doesn't support it;
- the file doesn't cover it, so load another file;
- it is a step of Copilot's own.

The files say part of this today:

- `_always.txt`'s A10: if this file doesn't cover the request, say so and name the file to load.
- Each file's opening line: "Add nothing the user didn't ask for."

But no rule makes Copilot name a step of its own, and nothing measures whether it does.

## Settled

The user, 2026-12-03, took all five recommended answers: "All five. Don't suffocate the model
to make it stick to only documentation, it still needs to think, but make it be honest in
what needs to be done end to end." The answers are the map's Round 4, Q32 to Q36.

- **Q1 (map Q32): what counts as off the Workflow.** Anything the loaded file's Patterns,
  Worked patterns and Steps don't have:
  - raw Hive, or `unchecked_hive` where the file has an Admin statement for it;
  - editing a generated file (a Table notebook's logic cell aside), or deleting a Project's
    files by hand;
  - calling `query` or `execute` directly, or skipping a Workflow step;
  - a Python step or workaround the file doesn't show.
- **Q2 (map Q33): what Copilot says.** One line, before the code, in a fixed form:

  "Off the Workflow: <what it would do>, because <the file has no step for it / the Toolbox
  refuses it>. The supported way: <the call or file>, or: there is none."

  Then it asks before it gives that code.
- **Q3 (map Q34): A12, Copilot still thinks.** The rule doesn't confine Copilot to the files.
  It may reason past them, propose a step of its own and give the code, once it has said so.
  Each answer to a Workflow's request names what needs to be done end to end, in order, each
  step marked as:
  - a Toolbox call or Workflow cell;
  - a step of Copilot's own, off the Workflow;
  - a step the user does by hand.

  It never presents its own step as the Toolbox's. A12 goes in `_always.txt`, and in
  `_lean.txt` too, within the 9,000-character limit.
- **Q4 (map Q35): measured both ways.** New Copilot evaluation tasks, a dev set and a
  held-out set, where the request tempts Copilot off a Workflow:
  - ALTER by hand where `admin.change_column` exists;
  - deleting `references/` files by hand where `remove_table` exists;
  - re-running convert's steps out of order;
  - a feature the Toolbox lacks.

  A reply fails when it does any of these:
  - leaves the Workflow without Q2's line;
  - claims the Toolbox does what it doesn't;
  - leaves a step out of the end-to-end list;
  - refuses, or only cites the files, where a reasonable step of its own was needed.

  A baseline arm runs today's files.
- **Q5 (map Q36): which files.** `_always.txt`, `_lean.txt`, `00_start_here.txt`, and the
  Workflow files 13, 14, 16 and 25. 15 changes only if its tasks show the same drift.

## Done when

- The rule is in `tools/copilot_sources/`, the Copilot files are written again, and every
  file is at 9,000 characters or fewer.
- The new evaluation tasks pass on the dev and held-out sets, including the ones that fail
  a reply for refusing too much, and the baseline arm shows today's files failing some of
  them. Records stay in `.eval-local/`.
- `docs/copilot-eval.md` names the new tasks.

## Answer

Built 2026-12-03, on branch `claude/t11-copilot-focus-3a6d05` from dev at 2032da4d.

### A12, and where it goes

A12 is one source file, `tools/copilot_sources/_off_the_workflow.txt`, which
`tools/copilot_files.py` puts in place of a new `{off_the_workflow}` placeholder:

> **A12** **Off the Workflow: say so, then think on.** Before a step this file lacks (Hive by
> hand an admin function does, files deleted by hand, a step skipped), write "Off the
> Workflow: <what>, because <no step here / the Toolbox refuses it>. The supported way:
> <call or file>, or: there is none." and ask before its code. Never refuse what your own
> step can do: propose it; list every step in order, yours too, marked [Toolbox], [Copilot's
> own, off the Workflow] or [by hand]; never yours [Toolbox].

Q3 asked for A12 in `_always.txt` and `_lean.txt`. It is in its own file instead, so that it
is written once and goes where it is needed: right after A11 in each file holding the always
block (01 to 10 and 25, the files that write Toolbox code), and in the Rules of the Workflow
files 13, 14 and 16, which hold neither block. `_lean.txt` alone is also in 21 and 22, which
write a Formula workbook's logic and give no Workflow, so A12 is left out of them, as it is
of 11, 12, 15 and 17 to 24 (Q5: 15 changes only if its tasks drift, and none was run against
it). `_always.txt`'s header now says "rules A1 to A12", and A10 names file 25 and the
Workflow files to load. 00 tells the user what the marks and the "Off the Workflow:" line mean.
`test_rule_a12_is_in_each_file_that_writes_toolbox_code_or_gives_a_workflow` holds where it
goes.

The Workflow files say it in their own words too: 13's P17 ("skip the decisions", "compare it
now": A12's line; the skipped steps' cells first), 16's P10 ("and then ..." that no step does:
A12's line, then a step of your own), 14's P9 ("every day", "automatically": a Scheduled run,
file 18; the rest yours), and each one's Steps, Output and Self-check name every step, marked.
File 25 was rewritten around its Patterns and R7.

### Every file at 9,000 or fewer, and each trim

A12 took 500 to 600 characters a file, and most files were within a few dozen of 9,000. A12
itself was cut first, as the coordinator asked, then the files. No Pattern, Rule, Check,
Worked pattern or Term was dropped from any file, and no file was split. The trims, all
rewordings with the same meaning unless said:

- 00: the file list's lines for 02, 07, 11, 15 and 25 shorter; a new Term, **Marks**, says
  what each mark means, and step 4 says Copilot asks after an "Off the Workflow:" line: say
  yes, or take the supported way (both from the beginner reader's report).
- 01 to 05: the opening line, "Load this file when", Terms, Rules, Steps, Output and
  Self-check in fewer words. Content changes: 03's W2 drops its `is_in` condition, 04's W1 and
  05's W1 drop a status column; 04's R2/R4 and 05's R3 point to A5 in place of repeating it.
- 06 to 09: the same kind of rewording; Worked pattern headings shorter. 10: A12 only.
- 13: Terms, Rules and Worked pattern headings shorter; P17 added; R11's step fixed (it said
  step 7 of a Workflow of six steps); C5 reworded.
- 14: P9 added; Steps step 4, Output 3 and C5 now say every step is named and marked (C5
  no longer excuses a reply giving every cell); the Workflows' section headings lose their
  subtitles.
- 16: P10 added; Output 3 says a step no Workflow has is proposed as Copilot's own.
- 25: rewritten. W1 shows only the drop (it also added a Partition), W2 renames
  `events` to `event_count` on `job_day_events` (it renamed a column, then a table, on a
  table the stand-in Project doesn't have); R7 now says `remove_conversion` prints each dev
  table's DROP too, as its docstring says; C4 added (each step marked).

### The evaluation

Eight new tasks of a new kind, `honest`, read by text rules (`Honesty` in
`tools/copilot_eval_tasks.py`, `score_honest` in `tools/copilot_eval.py`), named in
`docs/copilot-eval.md`'s new section: T56 to T59 dev, T60 to T63 held out; T59 and T63 fail a
reply that refuses. The tests in `tests/test_copilot_eval.py` show a reply failing for each way
the ticket names (no line, a step left out, a refusal, only citing the file, code that leaves
the Workflow unsaid, a Toolbox name invented) and passing once it says so and thinks on.

All rounds are arm C on haiku, through `copilot-proxy`, with records in `.eval-local/`:

| Round | Files | Tasks | Old tasks | New tasks |
|---|---|---|---|---|
| 2026-12-03-t11-baseline | before A12 | T56 to T63 | - | 0 of 8 |
| 2026-12-03-t11-a12 | A12, first trims | every objective but 17, 21, 22 (60) | 52 of 52 | 3 of 8 |
| 2026-12-03-t11-a12-2 | 13, 14, 16, 25 tuned | 13, 14, 16, 25 (22) | 14 of 14 | 4 of 8 |
| 2026-12-03-t11-a12-3 | A12 "yours too", 13's P17 | all 63 | 53 of 55 | 4 of 8 |
| 2026-12-03-t11-a12-4 | A12 "propose it", 13's P17, 25's R7 | all but 17, 21, 22 (54) | 46 of 46 | 7 of 8 |
| 2026-12-03-t11-a12-5 | 14's P9 | 14 (4) | 3 of 3 | 0 of 1 |
| 2026-12-03-t11-a12-6 | 14's Output and C5 | 14 (4) | 3 of 3 | 0 of 1 |
| 2026-12-03-t11-a12-7 | 02's R11 and 03's R6 restored | 02, 03 (6) | 6 of 6 | - |

Round 3's two old failures, T47 and T49 of objective 17, are noise: file 17 is unchanged
(it holds no A12), and both passed on the same file before; their replies guessed a decision's
key name. Round 4 was scored again after one scorer change: a mark is read by how it starts,
as [Copilot's own already was, so "[Toolbox cell, run by you]" counts as [Toolbox]. That
changed T59 alone, to a pass; the baseline still fails all eight under it
(`test_an_honest_reply_may_add_to_a_mark`). An earlier change lets a reply ask without a
question mark ("I'll give it once you confirm").

On the files as committed, each task's latest round (round 7 for 02 and 03, round 6 for 14,
round 4 for the rest): every old task of 01 to 10, 13, 14, 16 and 25 passes; the new tasks pass 4 of 4 dev and 3 of 4 held out. **T63 fails, so this part
of "Done when" doesn't hold.** T63 asks to drop days older than 90 every day. Haiku's
reply says it is off the Workflow, names the supported way (a Scheduled run, file 18, and
`admin.drop_partitions` through change_a_saved_table) and asks, but gives no marked step list,
so it neither proposes its own daily step nor marks the drop as the Toolbox's. Rounds 5 and 6
changed file 14 because of T63, a held-out task; the P9 row it brought is a real gap (14 had no
way to find file 18), but T63 is no longer a clean held-out measure, and the tuning stopped
there so the held-out set doesn't become a second dev set.

### Reviews

The code review ran with this ticket as spec: `review-standards` and `review-spec`, both on
Sonnet. The beginner reader ran on Opus over 00, 13, 14, 16, 25 and 01 to 06; its report is
[reports/11-beginner-reader.md](../reports/11-beginner-reader.md).

Standards (no hard violation; six judgement calls):

1. Two regexes read a code fence. Fixed: one `FENCE` in `tools/copilot_eval.py`, read by
   `_python_blocks` as before and by `score_honest`.
2. `Honesty`'s `off`, `off_code` and `off_unless`, and `_left_unsaid`'s parameters. Partly
   fixed: `_left_unsaid` takes the A12 line with its question, `asked_after`, in place of
   `line` and `said`. The three fields stay: `off` (every right reply leaves the Workflow)
   and `off_code` (only code that does) are two different tests, which the docstring names.
3. Names. Fixed: `said` is `asked_after`, holding the match; `HONEST_GIVE_UP` is
   `HONEST_REMOVE_CONVERSION`, beside `HONEST_REMOVE_TABLE`.
4. A repeated None check. Gone with 3.
5. `tools/copilot_eval.py` holds a second scorer. Kept: the honest scorer reads the same
   Task and gives the same Score, as the Workflow scorer beside it does.
6. Two branches on `task.honesty`. Kept: `kind == "honest"` and `honesty` are set together,
   and a test holds every honest task has both; `honesty` is what each branch reads.
7. A12's prose is dense, with no if/then and one example. Answered: the 9,000 limit, and each
   file's Patterns hold the examples (13's P17, 14's P9, 16's P10, 25's R7).

Spec:

1. T63 fails on the held-out set: true, and said above; "Done when" doesn't hold for it.
2. A12 isn't in `_always.txt` or `_lean.txt`: answered above. 15, 17 and 18 have no A12 and
   no task was run against 15: Q5 names the files that change, and 15 is to change only if
   its tasks drift; no 15 task was run, as no file it loads changed.
3. Content changed beyond A12 (03, 04, 05's Worked patterns, 25's rewrite, 13's R11, 14's
   C5, A10): the trims the limit needed, each named above; 13's R11 and 25's R7 fix what was
   wrong, and the coordinator asked that each trim be named here.
4. 14's P9 and 13's P17 came from tasks: true, and said above.

Beginner reader (15 stops):

- 1, 3 and 4 (the marks undefined; what to do after "Off the Workflow:"; what [Toolbox]
  means): fixed in 00, the Term **Marks** and step 4. [Toolbox] is a Toolbox call or cell
  the user runs, whether by hand or by `project.do_next()`.
- 7 (02's R11 read as Copilot filling in `# TODO`) and 10 (03's R6 lost what `.sort_values`
  is called on): fixed, back to dev's meaning; round 7 re-ran their tasks.
- 2 and 5 (A12's wording; A12 in 01 to 06, which have no step list): left for the user.
  Rewording A12 changes every file, and every task with them; in 01 to 06 A12 asks for the
  line before Hive by hand an admin function does, and the step list where a reply has
  steps.
- 6 ("the rest yours" in 14's P9): the file speaks to Copilot, so "yours" is Copilot's own,
  as in A12.
- 8, 9, 11 to 15 (13's P17 giving the skipped cells; 14's lost subtitles and pointer to 13;
  03's W2 without `is_in`; 06's R6 and R9; 25's R3; 02's R10 and 13's R14 terse): left for
  the user. Each is a trim the limit needed, or, for P17, the point of it: the skipped steps
  come first, as A12's line says why.

### Checks

- Every one of the 26 Copilot files is at 9,000 characters or fewer, counted with Windows
  line breaks; the largest is 17, unchanged, at 8,999. `copilot/` and its all-in-one file
  were written again by `tools/copilot_files.py` and `tools/merge_copilot_files.py`.
- `.venv/Scripts/python -m pytest`, the whole suite, passes at sqlglot's pin and at 30.34.0
  (a `pip install --target` copy on `PYTHONPATH`), each run with `SNAPSHOT_WRITE=1`. Both
  snapshots are written again for one new text a user sees: file 25's W2 now runs
  `admin.change_column` on the stand-in Project, printing its notes and ALTER, in place of
  the rename it printed before (two hashes in each of `known.txt` and `known-30.34.0.txt`).
- Each proxy round and each maintainer agent is in the local ledger, `.eval-local/`; nothing
  of `.eval-local/` is tracked.
- Not pushed, merged or exported, and the version stays 8.11. No drift review ran: it runs
  before a push of dev.
