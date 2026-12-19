# Beginner reader: ticket 05, Copilot changes only what's asked, briefly, and keeps what worked

Beginner reader report for ticket 8.12-05 ("Copilot changes only what's asked, briefly, and keeps what worked")

Ticket file: .claude/worktrees/t812-05-brief/.scratch/toolbox-8-12/issues/05-only-what-is-asked.md. The path in the task, `05-copilot-changes-only-whats-asked.md`, does not exist; this is the ticket's real name.

What I read: a user sees only one part of this change, the "Always" block. It is written from tools/copilot_sources/_always.txt into copilot/01 to 10 and copilot/25, and into copilot/all_in_one/all_copilot_files.txt. The change touches no docstring, refusal, printout, README or Worked example, so steps 1 to 3 of my reading order (the cheat sheet, the docstrings, a Worked example) have nothing new in them for this ticket. I read the new block where it sits in .claude/worktrees/t812-05-brief/copilot/01_imports_and_project.txt (lines 57 to 95), checked it against that file's Steps, Output and Self-check, and also looked at the Output sections of 07 and 09. Line numbers below are from copilot/01. Each file holds the same text a few lines higher or lower.

Stops

1. copilot/01 line 66: "is_not_in, is_null, is_not_null, all_of, any_of. WHERE(a, b) needs both."
   - Expected: what WHERE does with two Conditions. The old wording said it: "keeps rows where both hold".
   - Confused: "needs both" reads as "WHERE needs two arguments". It could also mean "both must be true". I only worked out the second meaning by thinking of SQL AND. The ticket says the new wording "says the same", but to a beginner it does not.
   - Held me: a reread, close to stuck.

2. copilot/01 line 84: "- **Brief**: code first, then at most three sentences, only what to do or decide; A12 apart." Compare line 175: "2. **Notes**: a few plain sentences: what it gives, each opt-out and why."
   - Expected: one rule for how long a reply's prose may be.
   - Confused: the two lines disagree. Output wants "what it gives" and each opt-out with its reason. Brief allows only "what to do or decide". "A few" and "at most three" may or may not match. I could not tell which one wins. copilot/09 line 157 ("then a sentence on what changed and why") and copilot/07 line 155 have their own Output rules too.
   - Held me: stuck.

3. copilot/01 lines 78 to 81 (A10): "load 01 Projects, 02 Table references, 03 Statements, 04 joins, 05 windows, subtotals, 06 saving tables, ... 10 labels, Hive by hand, ... 17 Run values, seeds, 18 Scheduled runs, ... Excel, 15 with 11, 12; in none, A12."
   - Expected: one number per topic, as in the old "05 windows and subtotals" and "10 labels and Hive by hand".
   - Confused: with "and" replaced by commas, "subtotals", "Hive by hand" and "seeds" look like list items that have lost their file numbers. "Excel, 15 with 11, 12" took several readings before I saw it meant "for Excel, load 15 with 11 and 12".
   - Held me: a reread.

4. copilot/01 line 84: "A12 apart."
   - Expected: a plain word. I didn't know what "apart" meant here.
   - Confused: I had to jump ahead to A12 (line 90), which comes after this line. Only then did I guess it meant "A12's step list doesn't count toward the three sentences". The ticket says this outright ("A12's step list stands apart"), but the file doesn't.
   - Held me: a reread.

5. copilot/01 lines 85 and 86: "- **Keeps what worked**: on a refusal or correction, change only what it names; recheck each Self-check line the last reply met."
   - Expected: to know what "Self-check" is, and which reply is "the last reply".
   - Confused: "Self-check" isn't defined until line 177. "The last reply" could be Copilot's earlier answer or the user's message. "It names" could point back to the refusal or to the correction. I settled on Copilot's previous answer, but it was a guess.
   - Held me: a reread.

6. copilot/01 line 57: "## Always: A1 to A12 and named rules"
   - Expected: A1 to A12 in order, with the named rules after them, as the heading suggests.
   - Confused: the three named rules sit between A10 and A11 (lines 82 to 86). I scanned for A11 and A12, found them after the named rules, and stopped to check I hadn't missed a part.
   - Held me: a moment.

7. copilot/01 line 72: "- **A8** Opt out (`reads_all_partitions=True`) only if asked for what it allows; comment why."
   - Expected: a clear sentence. The old one was "only when the user asks for what it allows, and say why in a comment".
   - Confused: in "only if asked for what it allows", it's not clear who asks, or whether "it" is the opt-out. "Comment why" also reads like the user being told to comment.
   - Held me: a reread.

8. copilot/01 lines 70 and 71: "- **A7** Run a read with `run_query(s, query)`, a write with `run_execute(s, execute)`, after `from warehouse import query, execute`; never call them yourself."
   - Expected: to be told not to call `query` and `execute`. The old text named them.
   - Confused: the nearest names before "them" are run_query and run_execute, so for a moment it read as "never call run_query yourself", which is the opposite of the rule.
   - Held me: a reread.

9. copilot/01 lines 67 to 70 (A5): "Bound every read of a partitioned table by a partition column, as `equals(t.dt, "2026-09-24")` ... bounds nothing; no partitions, no bound."
   - Expected: the old list of ways to bound a read: between, is_in, last_n_days.
   - Confused: with only `equals` shown, I wondered whether a range such as `between` or `last_n_days` counts as a bound. "no partitions, no bound" is so short it reads like a slogan. I decided it means "a table with no partitions needs no bound".
   - Held me: a moment.

10. copilot/01 line 65 (A3): "Name every calculation with AS: `AS(count_rows(), "runs")`; a plain column needs none."
    - Expected: the old note that `+ - * /` work on Columns. A1 (lines 58 to 60) now says there are no SUM, AND or CASE functions.
    - Confused: with arithmetic no longer mentioned next to "no SUM ... function", I briefly wondered whether `a / b` on Columns is allowed. File 03's examples answer it, but only if I go and look.
    - Held me: a moment.

11. copilot/01 line 82: "- **Only what's asked**: give back only the cells the change touches; never rename, reorder or restyle what the request didn't name."
    - Expected: to know which "cells" these are. I took them to be notebook cells.
    - Confused: line 174 says the Output is "one ```python block for a notebook cell". If a change touches two cells, may the reply hold two blocks? The two rules don't say how they fit together.
    - Held me: a moment.

Unchanged and outside what I was asked to read, but worth knowing: none of the three new rules reaches copilot/13, 14, 16 to 18, 19 or the Excel files, because those files don't take the Always block. A user working on a Workflow therefore sees different guidance from one building a Statement. The ticket's Comments already record this for the maintainer to decide.

The three costliest stops, most costly first:
1. Stop 2: Brief's "at most three sentences, only what to do or decide" disagrees with each file's Output section ("a few plain sentences: what it gives, each opt-out and why"), and I couldn't tell which wins. (Stuck.)
2. Stop 1: "WHERE(a, b) needs both" reads as "needs two arguments", not "keeps rows where both hold". (A reread, close to stuck.)
3. Stop 3: A10's list, where the commas that replaced "and" leave "subtotals", "Hive by hand" and "seeds" without file numbers, and "Excel, 15 with 11, 12" reads like a puzzle. (A reread.)

All 11 stops come from wording that was cut to fit the 9,000-character limit (stops 1, 3, 7, 8, 9, 10) or from the new rules leaning on terms explained later in the file (stops 2, 4, 5, 6, 11). I edited nothing.
