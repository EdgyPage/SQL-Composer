Beginner reader report: Toolbox 8.12, ticket 05 (Copilot changes only what's asked, briefly, and keeps what worked)

Worktree: .claude/worktrees/t812-05-brief
Change read: `git diff 7c1fa793`. The ticket file is actually `.scratch/toolbox-8-12/issues/05-only-what-is-asked.md`, not the `05-copilot-changes-only-whats-asked.md` named in the task.

Scope: this change touches no public docstring, refusal, printout, README or Worked example. What a user sees is the Copilot files in `copilot/`. So I read the rewritten "Always" block and the three new named rules where they land: in full in files 03, 11, 13, 15, 19 and 21, and by grep in the others. There is no Statement to run, so I skipped reading order step 3 (a Worked example). I used `CONTEXT.md` once: it has no entry for "Self-check", "named rule", or "refusal" in the Copilot sense.

All paths below are under .claude/worktrees/t812-05-brief/copilot/. Line numbers are in the generated files.

## Stops

1. **03_build_a_statement.txt:55**, "## Always: A1 to A12 and named rules"
   - The heading made me expect A1 to A12 and then the named rules. Instead the three named rules (lines 80 to 82) sit between A10 (line 79) and A11 (line 83).
   - I had to check whether A11 and A12 belong to the named rules or to the A list.
   - Cost: a reread.

2. **03_build_a_statement.txt:81**, "- **Brief**: code first, then at most three sentences, only what to do or decide; step lists apart."
   - "step lists apart" has no verb, so I couldn't tell what it asks.
   - Only the ticket (line 22, "A12's step list stands apart") told me it means A12's step list doesn't count toward the three sentences.
   - Cost: stuck.

3. **03_build_a_statement.txt:82**, "- **Keeps what worked**: on a refusal or correction, change only what it names; recheck each Self-check line met before."
   - "met before" by what? I took it to mean "that the last reply met", which is the ticket's Settled wording with "the last reply" cut.
   - "Self-check" isn't defined until line 180 and isn't in CONTEXT.md, so this was a lookup.
   - "it" in "what it names" could mean the refusal or the correction. Readable, but only after a reread.
   - Cost: a reread plus a lookup.

4. **03_build_a_statement.txt:81 against :175-178**, Output: "2. **Notes**: a few plain sentences: what it gives, each opt-out and why."
   - Brief says the sentences hold "only what to do or decide". The Output says they hold "what it gives". I couldn't tell which wins.
   - The same clash shows in 21_growing_a_converted_pivot.txt:142-145 ("**Notes**: a few plain sentences: each column the Table reference gains or loses").
   - Cost: stuck.

5. **15_excel_workbook_steps.txt:49 against :87-96**, "Reply with these parts, in this order, and nothing else: 1. **Map** ... 2. **Hive** ... 3. **Next**"
   - Brief says "code first". The Output says Map first, then Hive, then a fixed "Next" sentence that is longer than one line.
   - Two direct orders in the same file disagree. The ticket admits this is still open ("Brief's 'code first' against 15's Output (Map first)").
   - Cost: stuck.

6. **19_metric_request.txt:78 against :7 and :98**
   - Line 7 says "You hone the metric and write no SQL or Python". Yet Brief (line 78) says "code first".
   - Line 98's fix, "the Metric request, Brief's code, in a text block", made me stop: is plain text "code"?
   - While asking questions, each message has its own three parts (line 95), and Brief's "at most three sentences" doesn't obviously apply to them.
   - Cost: a reread.

7. **13_workflows.txt:41 and :164 against :77**
   - R1 says "**The names cell comes first, filled in, every time.**" and C1 says "The names cell is first, filled in". Only what's asked (line 77) says "give back only the cells or lines the change touches".
   - If I ask to change one Decision, does Copilot return the names cell too? "every time" says yes; Only what's asked says no.
   - Cost: a reread.

8. **13_workflows.txt:158-161**, Output: "1. The Workflow and the user's step, in one line. 2. Each cell asked for in a ```python block ... 3. Every step, in order"
   - A prose line comes before the code, against Brief's "code first". It's a small clash, but a second one of the same kind.
   - Cost: a moment.

9. **11_excel_formula_workbooks.txt:112 and :120-122**
   - The three rules sit under the heading "## Rules: refused, NULL in its place, and named", so at first I read them as rules about refused formulas.
   - In this file "refusal" already means X1's refused formulas, so "on a refusal or correction" reads as "on a formula X1 refuses".
   - In a file about Excel workbooks, "give back only the cells ... the change touches" reads as spreadsheet cells, not notebook cells.
   - File 11 also has no Output section, so "code first" has nothing in the file to attach to.
   - Cost: a reread, close to stuck.

10. **03_build_a_statement.txt:73**, "- **A8** Opt out (`reads_all_partitions=True`) only if asked for what it allows; comment why."
    - "only if asked for what it allows" took two passes: it means "only if the user asked for what the opt-out allows".
    - Cost: a reread.

11. **03_build_a_statement.txt:71**, "- **A7** After `from warehouse import query, execute`, never call those two: run a read with `run_query(s, query)` ..."
    - At first I read it as "once you've imported them, never use them". Then I saw they are passed to `run_query` / `run_execute`.
    - Cost: a moment.

12. **03_build_a_statement.txt:76-79**, "... 25 ALTER and removing; Excel: 15+11+12; in none, A12."
    - "15+11+12" I could work out. "in none, A12" is cryptic: it means "if no file covers it, follow A12".
    - Cost: a reread.

13. **03_build_a_statement.txt:66-69**, "Matching it to another table's column bounds nothing; no partitions, no bound."
    - "no partitions, no bound" took a moment to read as "a table with no partitions needs no bound". The old wording said that outright.
    - Cost: a moment.

14. **03_build_a_statement.txt:4**, "Add nothing the user didn't ask for."
    - The file's opening line already says what Only what's asked (line 80) says. I stopped to check whether the two rules differ: one is about adding, the other about renaming or restyling.
    - Cost: a moment.

## Three costliest stops, most costly first

1. **Brief's "code first" against each file's Output section** (stops 4, 5, 6 and 8; worst at 15_excel_workbook_steps.txt:87-96, "Reply with these parts, in this order, and nothing else: 1. **Map**").
   - Each file's Output section and the shared Brief rule are both stated as orders, and they disagree on what comes first and how much prose follows.
   - A reader, or Copilot, has to guess which one wins. Nothing says "the Output section wins" or the other way round.
2. **"step lists apart"** (03_build_a_statement.txt:81, and the same line in every file but 00).
   - It can't be understood from the Copilot files alone. It only makes sense after reading the ticket's Settled line about A12.
3. **The rules' placement and words in file 11** (11_excel_formula_workbooks.txt:112-122).
   - Under a "refused" heading, in a spreadsheet file, "refusal" and "cells" both take the file's local meaning (an X1 formula, a spreadsheet cell), not the meaning the shared rule intends.

I only advise: no file was edited.
