# Copilot writes Convertible Hive

Type: task
Status: open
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
- Each rule names the baseline task that failed without it, in the ticket's Answer.

## Files

- `tools/copilot_sources/_convertible.txt`: new.
- `tools/copilot_files.py`: its placing.
- `tools/copilot_sources/` 00, 10, 11, 12, 15, 19, 20, 23, 24.
- `copilot/`: written again.

## Comments
