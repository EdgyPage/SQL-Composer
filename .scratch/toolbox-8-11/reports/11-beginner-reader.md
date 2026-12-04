# Beginner reader: ticket 11, Copilot stays on the Workflow

Run 2026-12-03 on the newest Opus, over the Copilot files ticket 11 rewrote: 00, 13, 14, 16,
25, then 01 to 06, with `git diff dev` beside each. It only advises. Its report, lightly cleaned:

## Stops

1. **00 and the A12 line in every file: "[Toolbox], [Copilot's own, off the Workflow] or
   [by hand]".** None of the three marks is defined anywhere. File 13 step 4 maps open
   Decisions to [by hand], but "by hand" means other things too: in 06 R8, "By hand:" is
   sending with `run_execute`; in 25 R7 and C3, "Never delete files by hand"; in 25's Terms,
   an Unchecked statement is "Hive by hand". So when a reply says "[by hand]", I can't tell if
   it means a decision I make, code I run, or something forbidden. **Stuck.** What would
   help: one line per mark in 00's Terms.
2. **The A12 rule itself: "Before a step this file lacks (Hive by hand an admin function
   does, files deleted by hand, a step skipped)" and "never yours [Toolbox]".** I read "Hive
   by hand an admin function does" three times before I saw it meant "Hive typed by hand for
   a job an admin function already does". "Think on" is an idiom I had to guess at.
   **Reread, twice.** Writing out the missing words would fix it.
3. **00 step 4: "its own follows an "Off the Workflow:" line: decide on it first."** Decide
   what, and how do I tell Copilot? A12 says Copilot "asks before its code", but 00 never
   says Copilot will stop and wait for my yes. 16 P10 ("then a step of your own") also leaves
   me unsure whether code comes now or after I answer. **Stuck.** What would help: "Copilot
   asks first; reply yes for its code, or follow 'The supported way'".
4. **[Toolbox] against the step notes.** Each Workflow step says "it is a call to the
   warehouse, yours to run" or "project.do_next() runs it for you", but both kinds get marked
   [Toolbox]. So does [Toolbox] mean it runs by itself, or that I run Toolbox code? 25
   Output's "a DROP a remover prints too" fits no mark at all. **Reread.**
5. **The new A12 in 01 to 06, where there is no Workflow.** Their Output lists only Code and
   Notes, with no step list. I can't predict whether a simple count will come back with
   marks or an "Off the Workflow" line. **Reread.**
6. **14 P9: "a Scheduled run, file 18; the rest yours".** In A12, "yours" means Copilot's
   own steps; in the step notes, "yours to run" means mine. **Moment.**
7. **02 R11: "fill it in if you can"** (dev said "when the user can"). Now it reads as
   Copilot filling in `# TODO` lines itself. **Moment.**
8. **13 P17: "skip the decisions" leads to "the skipped steps' cells first".** I ask to skip
   and get those cells anyway. Only the "because" in A12's line would explain why.
   **Moment.**
9. **14 no longer points to file 13.** The objective line that said "File 13 converts Hive,
   file 16 promotes" is gone, and 14 has no A10. The step headings also lost their
   subtitles: "references: Table references for tables you read" was the only plain-words
   gloss I had. **Moment.**
10. **03 R6: `.sort_values("minutes")`** now stands with no `run_query(s, query)` in front,
    so it isn't clear what it is called on. **Moment.**
11. **03 W2: the Derived table lost its `is_in` filter.** Without it I couldn't see why the
    example needs a Derived table at all. **Moment.**
12. **06 R6: "`preview()` and `write()` call `rows(DAY)`".** W2's `rows()` takes no day, and
    the exact `statement(*rows(DAY))` forms were cut. **Reread.**
13. **06 R9: "Else the next cell runs ...".** "Else" of what? It only makes sense after
    rereading R8. **Moment.**
14. **25 R3: "a type holding every old value, then each logic naming the old column changed
    by hand".** **Reread.**
15. **02 R10 cites "(14)" and file 13 R14 has "staging, view fold".** Both too terse.
    **Moment.**

## The three costliest

1. The marks are never defined, and "[by hand]" clashes with the other uses of "by hand"
   (stops 1 and 4).
2. After an "Off the Workflow:" line I don't know what to do: whether code is coming, or how
   to approve (stop 3).
3. The A12 wording itself, and the same A12 dropped into 01 to 06, which have no Workflow
   and no place for a step list (stops 2 and 5).

The ticket's Answer says what was done with each stop.
