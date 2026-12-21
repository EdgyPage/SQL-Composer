# Ticket 10 beginner read

Paths below start at `sqlglot_composer/` unless marked otherwise.

1. `onboarding/adding.py:21` — “Add a table's file from your Project or its admin/ folder.” **A moment.** I thought I was selecting an existing file. The examples clarified that this is where I run the call.
2. `onboarding/adding.py:23–24` — “Give your query for a source” and “from DESCRIBE”. **A reread.** I expected SQL text. The type hint told me to pass a function. I looked up “Partition” in `CONTEXT.md:622–625` to understand what gets counted.
3. `onboarding/adding.py:26–28` — “Leave query out for a Saved table” and “prints the Decision lines waiting for you.” **A reread.** I looked up “Saved table” and “Decision” in `CONTEXT.md:438–445,167–181`. I expected the printed lines to cover every blank. The Template also needs source imports, columns and a location.
4. `project_templates.py:660–662` — `KIND = "<rebuilt or history>"` and `WRITE = None`. **Stuck.** If I choose history, what goes in `WRITE`? `CONTEXT.md:454–460` describes the choices without Python values. The Worked example combines replacement and addition in `worked_examples/statements/saved_table.py:52,69` without showing a `WRITE` answer.
5. `onboarding/adding.py:49–51` — “the Lineage state can't record the table's columns.” **A reread.** I checked `CONTEXT.md:595–601` to understand what failed. I still wondered what to run after completing the file.
6. `onboarding/files.py:85–87` — “Paste the lines below above the call”. **A reread.** I expected to choose first. Pasting and running unchanged already chooses replacement. I needed to read through “keep” before acting.
7. `onboarding/files.py:41` — “Choose a name starting with a letter”. **A moment.** `ops.class` already does. I inferred that Python keywords are excluded.

## Most costly, in order

1. Choosing `WRITE` for history.
2. Distinguishing printed Decisions from all remaining edits.
3. Understanding the preselected overwrite answer before rerunning.
