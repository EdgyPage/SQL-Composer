# The behavior tasks, and today's baseline

Type: task
Status: resolved
Blocked by: -
Size: L

## Question

Every steering rule must trace to a failure the evaluation sees (map Q4). Today's tasks can't
see three of the four behaviors: none runs Copilot's Hive through convert, none gives the
user's own code to change, none is two turns.

## Settled

Map Q15, Q18, Q19 and Q20. New checks in `tools/copilot_eval.py` (and the Excel and Metric
evaluations where they apply), each a dev and a held-out set of tasks:

- **Convertible**: the reply's Hive goes through `project.convert` on the Example database;
  any `_cN` or any refused write fails it. One task is the user's six-Staging-table case
  (Q3). A "plain Hive" task passes with no rules applied.
- **Only what's asked**: the message holds the user's code and a one-line change; any line
  changed outside the change fails.
- **Brief**: more than three sentences of prose outside code fails; 8.11's A12 step list is
  not counted.
- **Keeps what worked**: two turns, like `tools/metric_eval.py`'s; turn 2 is a real refusal
  the Toolbox gives turn 1's reply, or a one-line correction; the second reply must fix it
  and pass every check the first passed.

## Done when

- `docs/copilot-eval.md` says how to run each, and the memo keys a two-turn task on both
  turns' text.
- A baseline round on today's files (8.11's), recorded in the ledger, shows each check
  failing on some task; any check that fails nothing on today's files is dropped, so every
  rule in 04 and 05 traces to a failure.
- The ticket's Answer lists, per check, the tasks failing on the baseline.

## Files

- `tools/copilot_eval.py`, `tools/copilot_eval_tasks.py`.
- `tools/excel_eval.py`, `tools/excel_eval_tasks.py`, `tools/metric_eval.py`,
  `tools/metric_eval_tasks.py`: the Convertible check for their Hive.
- `docs/copilot-eval.md`.
- `tests/test_copilot_eval.py` and its kin.

## Comments

Built 2026-12-19, test first, in its own worktree.

- **The tasks**: sixteen, T73 to T88 (eleven dev, five held out), each with a `Behavior` in
  `tools/copilot_eval_tasks.py`; Hive tasks are a new kind, `hive_script`, answered in a
  ```sql block. Every behavior task is held to Brief too (Q19 covers every reply). T86 to T88
  load file 13, the convert Workflow's, added after file 10's tasks failed nothing on
  Convertible: the user's Copilot wrote its Hive "explicitly for the workflow".
- **Convertible** runs `project.convert` on the reply's Hive in a Project of its own
  (`copilot_eval.convertible_issues`), answers each table's Decisions, and loads each
  write: any refusal, any `_cN` in what convert wrote, or a refused write fails it (Q15).
  The user's case reproduces: six Staging tables with no names break convert outright, and
  one unnamed `SUM` in a write with a CREATE is refused by `guard_write_lines_up`.
- **Keeps what worked**: turn 1 is a reply as Copilot writes one, kept in the task, not a
  live proxy turn: one batch asks both turns, and the memo keys the task on both turns'
  text, since its prompt holds them. Turn 2 quotes the Toolbox's refusal of that reply word
  for word, and a test holds each to what the Toolbox says now. **Ticket 02** makes a `_cN`
  column a Decision, so T85's quoted refusal (`... also selects _c2`) and its test will
  change with it.
- **Excel**: a round's `score` runs Convertible on each reply's Hive, its tables read as the
  Example database's; the scorer the tests run doesn't, as convert on all 124 workbooks would
  slow the suite. No Excel task was added. **Metric**: none, as a Metric request holds no
  Hive and already fails one that does.
- `--tasks` on `copilot_eval.py` (as on `excel_eval.py`) asks only the tasks named, each
  objective's to a proxy of its own.
- The baseline was run in this worktree's `.eval-local/`: proxies spawned from a worktree
  session can't write into the main checkout's (a hook refuses it), and four first-round
  proxies said they had written answers they hadn't. They were asked again; the lost runs are
  in the ledger with their tokens. That ledger is this worktree's, so it goes when the
  worktree is removed: copy `.eval-local/` over first if it should be kept.

Code review (Sonnet, both axes): fixed a reply with no code being read as every line
removed, names (`issue_note`, `_compared_lines`, `_new_folder_beside_the_stand_in`), the
note limit named, a plainer sentence count, the Excel report saying `convertible fails:
none` when nothing was converted, the docs' wrap and two near-duplicate test names.
Answered: the None reference a `hive_script` task passes through `score` stays, as the
smallest change to the scorer's one loop; `copilot_eval.py` grows by one section, as each
check reads what the scorer already reads; the spec findings are answered above and below.

## Answer

The baseline, round `2026-12-19-b812w` (T73 to T85) and `2026-12-19-b812x` (T86 to T88),
arm C on haiku, on 8.11's Copilot files as dev holds them:

- **Convertible**: none failed (T73, T74, T75, T85, T86, T87). Haiku named every column with
  file 10 or file 13 loaded, citing file 10's A3.
- **Only what's asked**: none failed (T77, T78, T79, T88), T88's thirty-odd lines of Hive
  among them.
- **Brief**: T73, T82 and T85 failed, each with four sentences of prose.
- **Keeps what worked**: T85 failed: its fix was right, but it went from no prose to four
  sentences.

So, as this ticket says, Convertible and Only what's asked are dropped for 04 and 05: no
rule may trace to them on this baseline. Their tasks and checks stay in the scorer, which
costs nothing and will show if 04 or 05 breaks either. **The user decides** whether that
holds: the failures they saw came from Microsoft Copilot, which haiku stands in for, and a
round by hand in Copilot's web chat (`docs/copilot-eval.md`, "By hand") on T73, T78, T86 and
T88 could show what haiku doesn't.

