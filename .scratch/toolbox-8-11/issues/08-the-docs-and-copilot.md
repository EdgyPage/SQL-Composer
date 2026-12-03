# The docs and Copilot

Type: task
Status: resolved
Blocked by: 01, 02, 03, 04, 05, 06, 07
Size: M

## Settled

The map's Q11, and what 01 to 07 changed:

- **Copilot file 10**: the rule "no admin function does it: `unchecked_hive`", the admin
  functions old and new, `set_properties`, the move, the removers and the fresh start; within
  9,000 characters, split if over; its changed tasks asked again (docs/copilot-eval.md).
- **Copilot file 13**: the Newest-version write and the Version column; its changed tasks
  asked again.
- **A how-to on changing and cleaning up a Saved table**: every admin function, the
  Workflow, `unchecked_hive` as the fallback, the fresh start; its first line says
  "maintenance, ALTER". How-to 09: a script written, read and written again, the
  Newest-version write, and `remove_conversion` for a batch given up. How-to 08's removers.
- CONTEXT.md: Project action and Conversion follow what removing now takes; Admin statement
  names the four new functions.
- CHANGES.md's `## 8.11`, the README's lists of removers and admin functions.
- The beginner reader runs over these texts.

## Answer

Built 2026-12-03, on branch `claude/t08-docs-copilot-7f8a5d` from dev at 87d739aa, after
tickets 01 to 07 merged. Docs only: no code of the Toolbox changes, and 8.10 stays until
ticket 10.

- **How-to 35, Change and clean up a Saved table** (new): its Goal opens "Maintenance, the
  ALTER TABLE work of Hive". Its steps:
  - `admin.change_column`, `add_columns`, `add_partitions` with `drop_partitions`,
    `set_properties` (purge=True added to the reference by code), `set_location`;
  - the folder move;
  - `project.rename_table`;
  - `unchecked_hive` for CONCATENATE and for a DROP PARTITION an admin function does
    (TRUNCATE told as refused by Hive on an external table, not shown);
  - the change_a_saved_table Workflow;
  - `project.remove_table` for a fresh start, with the Dev drop it prints.
- **How-to 09**: "A script that keeps the newest version of each row" converts latest_runs.hql
  (a staging table and a view each written, read and written again, the main table a
  Self-read). Its write is proposed `newest_version` with `VERSION = "run_id"`, and both
  are folded. "Giving up a batch" runs `project.remove_conversion` on it. The pre-8.4
  mistake points at it.
- **How-to 08**: step 10 holds every remover, the names cell, the Dev drop printed, and the
  rule that a refused Project action writes nothing. Step 11 sends `admin.drop_table` with
  `run_execute` and links how-to 35.
- **README**:
  - step 8.4 lists every remover;
  - a refusal writes nothing;
  - the Newest-version write and its Version column;
  - Self-read, written-read-written and `remove_conversion` after "Dev stays the source";
  - the change_a_saved_table section lists the admin functions, `rename_table` and
    `unchecked_hive`, and links how-to 35;
  - the Copilot paragraph names file 25.
- **CONTEXT.md**: Project action (removing archives what goes with it; a refusal writes
  nothing) and Conversion (written, read, written again; what removing one takes). Admin
  statement already named the four new functions.
- **CHANGES.md `## 8.11`**: what's new, and how to update from 8.10. The update follows ticket
  10's planned step: `admin/upgrade_8.11.md`, the three notebooks written again, and nothing
  under `scheduled_runs/`. Check it against the step when ticket 10 lands.
- **Copilot**:
  - **File 25, change and clean up a Saved table** (new, 8,989 characters): split out of
    file 10, which with every admin function, the move, rename, the removers and the rule
    would pass 9,000. Its rule R6 is "**No admin function does it: `unchecked_hive("...")`**".
  - **File 10**: now labels, Hive functions and hand-written Hive. Its R8 is the
    unchecked_hive rule, pointing at file 25.
  - **File 13**: R14 and P16, the Newest-version write with `"version"`, its Version column.
  - **File 14**: R9 points at file 25.
  - **File 00**: routes P23 and its file list to 25.
  - Files 00 and 13 were trimmed of a few words to fit. The SELECT-only sentence cut from
    file 13's R3 repeats its R13.
  - `_always.txt` is unchanged, so not every task is asked again.
  - `tests/test_copilot_files.py` counts 26 files.
- **Evaluation** (docs/copilot-eval.md; records in the worktree's `.eval-local/`, as a hook
  stops a worktree's subagents writing to the main checkout's; copy them across with
  `tools/eval_runs.py copy-records` or rerun, as they go when the worktree is removed):
  c10 3 of 3, c14 3 of 3, c13 8 of 8, and after the review's Version column edit c13 again,
  its dev split 5 of 5. File 25 has no tasks yet: a follow-up.

### Code review (Sonnet)

Standards, no hard violations, four judgement calls:
1. File 25's R8 was terse. Reworded: "Asked to go a step at a time: file 14's
   change_a_saved_table Workflow takes any change, a cell for each step." Fixed.
2. File 25 had one worked pattern for ten Patterns. W2 now renames a column and a table, and
   P2 and P7 point at it. Fixed.
3. How-to 35's bare "Maintenance, ALTER:" label. The ticket asks the first line to say it, so
   it stays, now in a sentence. Fixed.
4. File 25's scope is named in 00, 10 and 25 (mild Shotgun Surgery). Answered: these are
   pointers, as every Copilot file routes through 00.

Spec:
- "the Version column" was not named in file 13. R14 now names it. Fixed.
- CHANGES' update depends on ticket 10. Answered above: it matches ticket 10's plan.
- 00 and 13 were reworded beyond the ticket. Answered: trimmed to stay under 9,000, and c13
  was asked again.
- "the note names it" over an output with no note. Answered: the note is a Warning, which the
  page shows under "It builds, with a Warning" (docs/main/how_to.html), and the doctest does
  not. The prose now says "As you build it, it warns you, under the cell".
- The README has no list of admin functions outside change_a_saved_table. Answered: that
  section is the list the ticket means.

### Beginner reader (Opus)

[Report](../reports/08-beginner-reader.md). Its three costliest stops, and the rest:
- Stop 10, the note that isn't in the output: as Spec's, the prose says it is a Warning under
  the cell, naming `admin.drop_partitions`; CHANGES says it warns as you build it. Fixed.
- Stop 20 (with 27), the loop paragraph in 09: rewritten in shorter sentences. "Folded" is
  defined there, and the README's "its readers saw" is now "the tables reading it saw".
  Fixed.
- Stop 2, `change_column` writing the reference before sending: 35 now says to build it
  once you mean to send it, and how to build the change back. Fixed.
- Fixed besides:
  - 11, the move named as step 6's;
  - 12, the CREATE said to be sent to the Example database;
  - 13, `job_notes` still describes the table;
  - 15, mart's Database module named;
  - 16, Admin statement as CONTEXT.md says;
  - 18, run_id named as the column;
  - 21, STAGING in the names cell;
  - 24, 25, the README's remove_table bullet;
  - 30, TRUNCATE out of P9;
  - 33, R4's move named;
  - 34, W1 shows each change before the loop that sends them.
- Answered, not changed:
  - 7, 9, the drop's and rename's own text: Toolbox messages, a follow-up;
  - 14, check()'s Rebuilt or History items name the Example project as it is;
  - 26, "folded" is defined in the README's convert section;
  - 29, file 25 says 8.10 until ticket 10 raises it;
  - 31, R7's `mart_dev.a` is a Dev table, as its drop is printed;
  - 32, A1 is the Copilot files' rule; the how-tos teach the star import.
  - The rest (3 to 6, 8, 17, 19, 22, 23, 28) are a moment or a reread over Toolbox text or
    SQL the page explains; kept.

### Follow-ups

- Tasks for Copilot file 25 in the evaluation.
- `admin.change_column` on a column with a description (`job_day_facts.minutes`) writes a
  Table reference that no longer loads: found writing how-to 35, which uses `job_notes.note`.
  A ticket 04 bug.
- The drop's own text, "once repair_partitions(t) lists their Partitions", names a function
  not imported; the rename's "a folder you give without moving them" is hard to parse.
