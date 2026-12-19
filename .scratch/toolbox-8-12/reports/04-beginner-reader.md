# Beginner reader: ticket 04, Copilot writes Convertible Hive

Beginner reader report for ticket 04 (Copilot writes Convertible Hive), in the worktree .claude/worktrees/t812-04-convertible (diff against 1340eba0).

Scope: this ticket changes no Python docstring, refusal or Worked example. What a user sees is the Copilot files in copilot/: the new shared block (from tools/copilot_sources/_convertible.txt) placed in 10, 11, 12, 15, 20, 23 and 24, file 00's new rule and Term, file 19's new "Hive:" line, file 17's step 1 quote, and the wording trims in 00, 10, 11, 15, 17 and 19. I read them as a beginner pasting them into Copilot. I looked in CONTEXT.md only where a word stopped me, and those lookups are counted as stops.

## Stops

1. copilot/10_hand_written_hive_and_functions.txt:157 (the same block is at 11:141, 12:129, 15:144, 20:141, 23:68, 24:68): "- Alias each column, in each Staging table and the final SELECT, or it is named `_c0`."
   Expected: a word these files already use. Confused: none of the seven files defines "Staging table". I had to look it up in CONTEXT.md:363: "A table a long script writes with a CREATE TABLE ... AS SELECT". But the Excel files (11, 15, 20, 23) write CTEs, which file 15's Terms call a "Step". So in file 15 the same thing is now a Step, a CTE and a Staging table, and I could not tell whether the rules apply to CTEs at all. How long: stuck (lookup, and I am still unsure).

2. Same block, line 2: "- The final SELECT is the target's columns in order, or the write is refused."
   Expected: "target" to be defined, or to be a word I had seen. Confused: none of these files says "target". Is it the Saved table, the Excel Table, or the final? File 15 says "Final" and "its Table's columns". CONTEXT.md's own entry says "its table's columns". How long: a reread, then a guess.

3. Same block, last line: "Self-check: Every column has a name; the final SELECT is the target's columns in order."
   Expected: a Self-check line to be a "- [ ] **Cn**" checkbox under "## Self-check", which follows right after. Confused: here it is a loose line in the section above the real Self-check, with no ID. Is it part of the checklist or not? In file 15, C3's "each final's columns are its Table's, in order" was removed because this line "says it" (the ticket's words), but a reader of the checklist alone no longer sees it. How long: a reread.

4. Same block, opening line: "Unless the user says "plain Hive", write Hive convert takes without a guess:"
   Expected: a verb after "Hive". Confused: I first read "write Hive, convert, takes...". "convert" is the Workflow's name used as a noun, lowercase and with no article, and nothing near it says it is the convert Workflow. How long: a reread.

5. Same block, line 3: "- No `SELECT *` from a Staging table, or its columns are guessed."
   Expected: to know who guesses. Confused: guessed by whom, and with what result? Lines 1, 2 and 4 each name a concrete outcome (`_c0`, refused). This one is vague. How long: a moment.

6. copilot/10_hand_written_hive_and_functions.txt:154, the "## Convertible Hive" section in file 10.
   Expected: rules about Hive in a file that writes Hive. Confused: file 10's Output is "One ```python block for a notebook cell". Its Staging tables and final SELECT exist only inside an `unchecked_hive("...")` string, and the block does not say it applies only there. How long: a reread.

7. copilot/00_start_here.txt:61: "- **R10** Hive is Convertible Hive unless the user says "plain Hive"."
   Expected: R1 to R9 under "## Rules: when two lines seem to fit" each settle a routing clash ("...: 09", "...: 17"). Confused: R10 names no file and settles no clash. Is it an instruction to Copilot or to me, the person choosing files? And how do I "say plain Hive": in my request, or by loading something? How long: a reread.

8. copilot/00_start_here.txt:73-74: "- **Convertible Hive**: Hive convert takes without a guess: every column named, the final SELECT the target's columns in order."
   Expected: a Term in plain words for me, the human reader of file 00. Confused: "convert" and "target" again, and two colons in one line. The Term gives two of the four rules, so the definition is incomplete next to the block. How long: a reread.

9. copilot/19_metric_request.txt:101-102: "Hive: Convertible Hive: each Staging table written once, before it's read, never read with SELECT *; every column named, in each and in the final SELECT, its columns in order."
   Expected: a line my work chatbot (not Copilot) understands, since this text gets pasted to it. Confused: "Convertible Hive" and "Staging table" are this Toolbox's words, and the chatbot has no glossary. "in each and in the final SELECT" and "its columns in order" (whose columns, in what order?) took me two passes. Three clauses joined by colons and a semicolon. How long: stuck for a moment, then a reread.

10. copilot/19_metric_request.txt:95: "At the end, the Metric request in a text block, the Hive line under its title, a section per column..."
    Expected: "its title" to mean the request's title. Confused: I briefly read it as each column section's title, until I saw the template. How long: a moment.

11. copilot/11_excel_formula_workbooks.txt:111-112: "mark "text date". **A column no formula reads as a date stays as it is**:" then "shown, compared in -IFS or ordered on, `dt` is `dt`."
    Expected: the line wrapped like its neighbours. Confused: the reflow left one very long line and broke the sentence across a line break after the colon, so the rule looked like two rules. How long: a moment.

12. copilot/11_excel_formula_workbooks.txt:127-130, W1 "a formula typed over in one row": the Map sentence ("Map: Sources job_runs. Finals ... Typed over: hours where run_id is 103.") was removed.
    Expected: the worked pattern to show the Map that file 15's Output and this file's own rules ("named in the map") ask for. Confused: the Map is now shown nowhere in 11, and the Formula column Term was removed (the ticket says file 15 defines it). Reading 11 alone, "formula column" in C1 is undefined. How long: a reread.

13. copilot/10_hand_written_hive_and_functions.txt:18: "| P5 | Hive no function writes | `unchecked_column(...)` | R6 |"
    Expected: the call shown as P2 to P4 show theirs. Confused: the "..." hides the `{m}` placeholder form, which C2 then asks me to check ("each column a `{name}` placeholder"). I had to go down to R6 to see it. How long: a moment.

14. copilot/17_run_values_and_seed_limits.txt:78-81: "`OVERWRITE = {}`, ... `overwrite=OVERWRITE)`"
    Expected: each names-cell value to be explained somewhere in the file. Confused: nothing in file 17 says what OVERWRITE holds or why it is an empty dict. I guessed it comes from ticket 01's "convert stops before it overwrites". How long: a moment (a guess).

## The three costliest stops, most costly first

1. Stop 1: "Staging table" in the shared block is undefined in all seven files and doesn't match the CTEs and "Steps" the Excel files write. A reader can't tell whether the rules cover CTEs.
2. Stop 9: file 19's "Hive:" line is pasted to the user's chatbot but uses the Toolbox's own words ("Convertible Hive", "Staging table") and a tangled clause ("in each and in the final SELECT, its columns in order").
3. Stop 2 (with 4 and 8): "target" and the bare noun "convert" appear in the block and in file 00's new Term with no definition. The Term is the beginner's only definition of Convertible Hive, and it leans on both.
