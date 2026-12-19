# The behavior tasks, and today's baseline

Type: task
Status: open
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
